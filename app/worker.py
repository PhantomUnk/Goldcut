import json
import os
import queue
import re
import shutil
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import batches, db, editor, features as feat_mod, media, notify, paths, pipeline, rating, scenes as scenes_mod, settings, transcribe
from .batches import refresh_batch_status


def _apply_editor_final(out_dir, final, tmp_final, save_prev):
    prev_final = out_dir / "final.prev.mp4"
    if not save_prev:
        editor.replace_retry(tmp_final, final)
        try:
            prev_final.unlink(missing_ok=True)
        except OSError:
            pass
        return
    had_prev = False
    if final.exists():
        try:
            editor.replace_retry(final, prev_final)
            had_prev = True
        except Exception:
            pass
    try:
        editor.replace_retry(tmp_final, final)
    except Exception:
        if had_prev and not final.exists():
            try:
                os.replace(prev_final, final)
            except Exception:
                pass
        raise


class Worker:
    def __init__(self):
        self.q = queue.Queue()
        self.thread = threading.Thread(target=self._loop, name="worker", daemon=True)
        self.current = None
        self.cancel_event = threading.Event()
        self.parallel = 1
        self.executor = None
        self._futures = set()
        self._fut_lock = threading.Lock()
        self._slot_map = {}
        self._slot_lock = threading.Lock()
        self._scope_lock = threading.Lock()
        self._scope_tokens = {}
        self._token_info = {}
        self._file_latest = {}

    def start(self):
        try:
            cfg = settings.get_app_settings().get("transcribe") or {}
            self.parallel = max(1, min(8, int(cfg.get("parallel", 2))))
        except Exception:
            self.parallel = 2
        self.executor = ThreadPoolExecutor(max_workers=self.parallel, thread_name_prefix="analyze")
        self.recover()
        self.thread.start()

    def set_parallel(self, n: int):
        try:
            n = max(1, min(8, int(n)))
        except (TypeError, ValueError):
            return
        if n == self.parallel or self.executor is None:
            return
        with self._fut_lock:
            busy = bool(self._futures)
        if busy:
            return
        try:
            self.executor.shutdown(wait=False)
        except Exception:
            pass
        self.parallel = n
        self._slot_map = {}
        self.executor = ThreadPoolExecutor(max_workers=self.parallel, thread_name_prefix="analyze")

    def _slot_for_thread(self) -> int:
        if self.parallel <= 1:
            return 0
        name = threading.current_thread().name
        with self._slot_lock:
            if name not in self._slot_map:
                self._slot_map[name] = len(self._slot_map) % self.parallel
            return self._slot_map[name]

    def _new_token(self, kind: str, batch_id, file_id):
        ev = threading.Event()
        with self._scope_lock:
            self._token_info[ev] = (kind, batch_id, file_id)
            if batch_id is not None:
                self._scope_tokens.setdefault(("b", batch_id), set()).add(ev)
            if file_id is not None:
                self._scope_tokens.setdefault(("f", file_id), set()).add(ev)
                self._file_latest[file_id] = ev
        return ev

    def _release_token(self, ev, batch_id, file_id):
        if ev is None:
            return
        with self._scope_lock:
            self._token_info.pop(ev, None)
            if batch_id is not None:
                s = self._scope_tokens.get(("b", batch_id))
                if s:
                    s.discard(ev)
                    if not s:
                        self._scope_tokens.pop(("b", batch_id), None)
            if file_id is not None:
                s = self._scope_tokens.get(("f", file_id))
                if s:
                    s.discard(ev)
                    if not s:
                        self._scope_tokens.pop(("f", file_id), None)
                if self._file_latest.get(file_id) is ev:
                    self._file_latest.pop(file_id, None)

    def _is_latest_file(self, ev, file_id) -> bool:
        if ev is None:
            return True
        with self._scope_lock:
            cur = self._file_latest.get(file_id)
            return cur is None or cur is ev

    def cancel_scope(self, batch_id=None, file_id=None):
        with self._scope_lock:
            evs = set()
            if batch_id is not None:
                evs |= self._scope_tokens.get(("b", batch_id), set())
            if file_id is not None:
                evs |= self._scope_tokens.get(("f", file_id), set())
        for ev in evs:
            ev.set()
        return len(evs)

    def active_kinds(self, batch_id: int) -> set:
        with self._scope_lock:
            return {info[0] for ev, info in self._token_info.items() if info[1] == batch_id}

    def _token(self, cancel_event):
        return media.CancelToken(cancel_event, self.cancel_event)

    def _analyze_safe(self, payload):
        try:
            self.analyze_file(payload["file_id"], payload.get("cancel_event"))
        except media.Cancelled:
            pass
        except Exception as e:
            if db.query_one("SELECT id FROM files WHERE id=?", (payload["file_id"],)):
                traceback.print_exc()
                if db.query_one("SELECT id FROM batches WHERE id=?", (payload.get("batch_id"),)):
                    db.log_event(payload.get("batch_id"), f"Внутренняя ошибка анализа: {e}", "error")
        finally:
            self._release_token(payload.get("cancel_event"), payload.get("batch_id"), payload.get("file_id"))

    def _on_fut_done(self, fut):
        with self._fut_lock:
            self._futures.discard(fut)

    def _drain(self):
        while True:
            with self._fut_lock:
                futs = list(self._futures)
            if not futs:
                return
            for f in futs:
                try:
                    f.result()
                except Exception:
                    pass

    def recover(self):
        # прерванные перезапуском задачи возвращаем в очередь
        rate_files = db.query("SELECT id, batch_id FROM files WHERE status='analyzing' AND stage='rate' ORDER BY id")
        db.execute("UPDATE files SET status='pending', stage='', stage_detail='', progress=0 WHERE status='analyzing'")
        db.execute("UPDATE batches SET status='review', stage='', stage_detail='', progress=0 WHERE status='rendering'")
        for f in rate_files:
            b = db.query_one("SELECT status FROM batches WHERE id=?", (f["batch_id"],))
            if b and b["status"] != "archived":
                db.execute(
                    "UPDATE files SET status='analyzing', stage='rate', stage_detail='Оценка сцен', progress=0 WHERE id=?",
                    (f["id"],),
                )
                self.enqueue("rate", batch_id=f["batch_id"], file_id=f["id"], force=False)
        for f in db.query("SELECT id, batch_id FROM files WHERE status='pending' ORDER BY id"):
            b = db.query_one("SELECT status FROM batches WHERE id=?", (f["batch_id"],))
            if b and b["status"] != "archived":
                self.enqueue("analyze", file_id=f["id"], batch_id=f["batch_id"])
        for b in db.query("SELECT id, status, pending_task FROM batches WHERE pending_task != ''"):
            raw = b["pending_task"]
            if b["status"] == "archived":
                db.execute("UPDATE batches SET pending_task='', stage='', stage_detail='', progress=0 WHERE id=?", (b["id"],))
                continue
            try:
                task = json.loads(raw)
            except Exception:
                task = {}
            if not isinstance(task, dict):
                task = {}
            self.enqueue(
                "select",
                batch_id=b["id"],
                resegment=bool(task.get("resegment")),
                reset_user=bool(task.get("reset_user")),
                reapply_ratings=bool(task.get("reapply_ratings")),
                task=raw,
            )
        try:
            for b in db.query("SELECT id, status FROM batches"):
                if b["status"] in ("draft", "analyzing", "review"):
                    refresh_batch_status(b["id"])
        except Exception:
            pass

    def enqueue(self, kind, **payload):
        if "cancel_event" not in payload and (
            payload.get("batch_id") is not None or payload.get("file_id") is not None
        ):
            payload["cancel_event"] = self._new_token(kind, payload.get("batch_id"), payload.get("file_id"))
        self.q.put((kind, payload))

    def _loop(self):
        while True:
            kind, payload = self.q.get()
            try:
                if kind == "analyze":
                    fut = self.executor.submit(self._analyze_safe, payload)
                    with self._fut_lock:
                        self._futures.add(fut)
                    fut.add_done_callback(self._on_fut_done)
                else:
                    self.current = (kind, payload)
                    self._drain()
                    ev = payload.get("cancel_event")
                    if kind == "rate":
                        self.rate_job(
                            payload["batch_id"],
                            payload.get("file_id"),
                            payload.get("force", False),
                            ev,
                            only_unscored=payload.get("only_unscored", False),
                        )
                    elif kind == "select":
                        self.select_job(
                            payload["batch_id"],
                            payload.get("resegment", False),
                            payload.get("reset_user", False),
                            payload.get("reapply_ratings", False),
                            payload.get("task"),
                            ev,
                        )
                    elif kind == "render":
                        self.render_job(payload["batch_id"], ev)
                    elif kind == "editor_render":
                        self.editor_render_job(payload["batch_id"], payload.get("payload") or {}, ev)
            except Exception as e:
                if db.query_one("SELECT id FROM batches WHERE id=?", (payload.get("batch_id"),)):
                    traceback.print_exc()
                    db.log_event(payload.get("batch_id"), f"Внутренняя ошибка воркера: {e}", "error")
            finally:
                if kind != "analyze":
                    self._release_token(payload.get("cancel_event"), payload.get("batch_id"), payload.get("file_id"))
                self.current = None
                self.q.task_done()

    # ---------- анализ ----------

    def analyze_file(self, file_id: int, cancel_event=None):
        cancel = self._token(cancel_event)
        f = db.query_one("SELECT * FROM files WHERE id=?", (file_id,))
        if not f:
            return
        batch = db.query_one("SELECT * FROM batches WHERE id=?", (f["batch_id"],))
        if not batch or batch["status"] == "archived" or f.get("status") == "cancelled":
            return
        wd = paths.WORK_DIR / str(file_id)
        wd.mkdir(parents=True, exist_ok=True)

        def progress(stage, pct, detail=""):
            db.execute(
                "UPDATE files SET stage=?, stage_detail=?, progress=? WHERE id=? AND status='analyzing'",
                (stage, detail, round(max(0.0, min(100.0, pct)), 1), file_id),
            )

        db.execute(
            "UPDATE files SET status='analyzing', stage='probe', stage_detail='', progress=0, error=NULL, rating_error=NULL WHERE id=?",
            (file_id,),
        )
        try:
            media.check_cancel(cancel)
            src = Path(f["path"])
            if not src.is_file():
                raise media.MediaError(f"Исходник не найден: {src}")

            st = src.stat()
            sig_path = wd / "signature.json"
            old = None
            if sig_path.exists():
                try:
                    old = json.loads(sig_path.read_text("utf-8"))
                except Exception:
                    old = None
            if not isinstance(old, dict) or old.get("size") != st.st_size or abs(float(old.get("mtime") or 0) - st.st_mtime) > 0.001:
                for p in wd.iterdir():
                    if p.is_file():
                        p.unlink()
                old = None

            # 1) probe
            probe_path = wd / "probe.json"
            info = {}
            if probe_path.exists():
                try:
                    info = json.loads(probe_path.read_text("utf-8"))
                except Exception:
                    info = {}
                if not info.get("audio_meta"):
                    info = {}
            if not info:
                info = media.probe(src, cancel_event=cancel)
                probe_path.write_text(json.dumps(info, ensure_ascii=False), "utf-8")
            n_audio = int(info.get("audio_tracks") or 0)
            if n_audio < 1:
                raise media.MediaError("В файле нет аудиодорожек · нарезка по речи невозможна")
            tracks_meta = info.get("audio_meta") or [{"index": i} for i in range(n_audio)]
            roles = batches.file_roles({**f, "audio_tracks": n_audio, "tracks_json": json.dumps(tracks_meta, ensure_ascii=False)})
            if "voice" not in roles:
                raise media.MediaError("Не назначена дорожка «Голос» · анализ невозможен")
            bset = settings.batch_settings(batch)
            gains = batches.file_gains(
                {**f, "audio_tracks": n_audio},
                fallback=(bset.get("sound") or {}).get("gains_db"),
            )
            role_fp = ",".join(roles)
            sig = {"size": st.st_size, "mtime": st.st_mtime, "roles": role_fp}
            if old != sig:
                for p in wd.iterdir():
                    if p.is_file() and p.name != "probe.json":
                        p.unlink()
                sig_path.write_text(json.dumps(sig), "utf-8")
            mode = "roles"
            db.execute(
                "UPDATE files SET duration=?, fps=?, width=?, height=?, audio_tracks=?, tracks_json=?, roles_json=?, gains_json=?, mode=? WHERE id=?",
                (
                    info["duration"], info["fps"], info["width"], info["height"], n_audio,
                    json.dumps(tracks_meta, ensure_ascii=False),
                    json.dumps(roles, ensure_ascii=False),
                    json.dumps(gains, ensure_ascii=False),
                    mode, file_id,
                ),
            )
            f.update(
                {
                    "duration": info["duration"], "fps": info["fps"], "width": info["width"], "height": info["height"],
                    "audio_tracks": n_audio, "tracks_json": json.dumps(tracks_meta, ensure_ascii=False),
                    "roles_json": json.dumps(roles, ensure_ascii=False), "gains_json": json.dumps(gains, ensure_ascii=False),
                    "mode": mode, "name": f["name"],
                }
            )
            voice_idxs = [i for i, r in enumerate(roles) if r == "voice"]
            app_idxs = [i for i, r in enumerate(roles) if r == "app"]

            app_s = settings.get_app_settings()
            whisper_model = app_s.get("whisper_model") or "large-v3-turbo"
            fallback_model = app_s.get("whisper_fallback_model") or "medium"
            tcfg = app_s.get("transcribe") or {}
            language = tcfg.get("language") or "auto"
            if str(language).lower() == "auto":
                language = None
            try:
                beam_size = max(1, min(10, int(tcfg.get("beam_size", 5))))
            except (TypeError, ValueError):
                beam_size = 5
            vad_filter = bool(tcfg.get("vad_filter", True))
            slot = self._slot_for_thread()

            # 2) аудио для анализа
            media.check_cancel(cancel)
            progress("audio", 3, "Подготовка аудио")
            wavs = []
            for i in voice_idxs:
                media.check_cancel(cancel)
                w = wd / f"voice_{i}.wav"
                if not w.exists():
                    media.extract_wav(src, i, w, cancel_event=cancel)
                wavs.append(w)
            game_wav = wd / "game.wav"
            if app_idxs and not game_wav.exists():
                try:
                    media.extract_mix_indices_wav(src, app_idxs, game_wav, cancel_event=cancel)
                except media.Cancelled:
                    raise
                except Exception:
                    pass

            # 3) транскрипция
            progress("transcribe", 8, "Загрузка модели распознавания речи")
            names = [f"transcript_v{i}.json" for i in voice_idxs]
            transcripts = []
            for i, (wav, name) in enumerate(zip(wavs, names)):
                media.check_cancel(cancel)
                tp = wd / name
                if tp.exists():
                    transcripts.append(json.loads(tp.read_text("utf-8")))
                else:
                    def cb(frac, i=i):
                        overall = 8 + 47 * ((i + frac) / len(wavs))
                        progress("transcribe", overall, f"Распознавание речи: дорожка {i + 1} из {len(wavs)}")

                    res = transcribe.transcribe(
                        wav, whisper_model, fallback_model, language, beam_size=beam_size, vad_filter=vad_filter,
                        progress_cb=cb, slot=slot, cancel_event=cancel,
                    )
                    media.check_cancel(cancel)
                    tp.write_text(json.dumps(res, ensure_ascii=False), "utf-8")
                    transcripts.append(res)

            # 4) VAD
            media.check_cancel(cancel)
            progress("vad", 57, "Поиск речи")
            vad_path = wd / "vad.json"
            if vad_path.exists():
                vad = json.loads(vad_path.read_text("utf-8"))
            else:
                per = [transcribe.vad_intervals(wav, cancel_event=cancel) for wav in wavs]
                speech = []
                for iv in per:
                    speech.extend(iv)
                vad = {"per_track": per, "speech": speech}
                media.check_cancel(cancel)
                vad_path.write_text(json.dumps(vad), "utf-8")
            speech = vad.get("speech") or []

            # 5) сцены (огибающие громкости, движение, границы по фразам и тихим местам, признаки)
            media.check_cancel(cancel)
            progress("scenes", 59, "Анализ громкости")
            fcfg = app_s.get("features") or {}
            feat_enabled = bool(fcfg.get("enabled", True))
            game_db = None
            gep = wd / "game_env.json"
            if app_idxs and (wd / "game.wav").exists():
                if gep.exists():
                    try:
                        game_db = json.loads(gep.read_text("utf-8")).get("db")
                    except Exception:
                        game_db = None
                if game_db is None:
                    game_db = feat_mod.wav_env_db(wd / "game.wav", cancel_event=cancel)
                    media.check_cancel(cancel)
                    gep.write_text(json.dumps({"step": feat_mod.STEP, "db": game_db}), "utf-8")
            voice_envs = []
            if feat_enabled:
                vep = wd / "voice_env.json"
                if vep.exists():
                    try:
                        voice_envs = json.loads(vep.read_text("utf-8")).get("voices") or []
                    except Exception:
                        voice_envs = []
                if not voice_envs:
                    voice_envs = [feat_mod.wav_env_db(w, cancel_event=cancel) for w in wavs]
                    media.check_cancel(cancel)
                    vep.write_text(json.dumps({"step": feat_mod.STEP, "voices": voice_envs}), "utf-8")
            motion_vals, motion_fps = None, 1.0
            if feat_enabled and fcfg.get("motion"):
                mp = wd / "motion_env.json"
                if mp.exists():
                    try:
                        mj = json.loads(mp.read_text("utf-8"))
                        motion_vals, motion_fps = mj.get("vals"), float(mj.get("fps") or 1.0)
                    except Exception:
                        motion_vals = None
                if motion_vals is None:
                    progress("scenes", 59.5, "Анализ движения")
                    motion_vals = feat_mod.motion_env(
                        media.require_tool("ffmpeg"), src, flags=media._flags(), cancel_event=cancel
                    )
                    media.check_cancel(cancel)
                    mp.write_text(json.dumps({"fps": 1.0, "vals": motion_vals}), "utf-8")
            media.check_cancel(cancel)
            progress("scenes", 61, "Нарезка на сцены")
            sp = settings.batch_settings(batch)["scene"]
            scene_list = scenes_mod.build_scenes(
                speech,
                info["duration"],
                pause_split=sp["pause_split"],
                max_scene=sp["max_scene"],
                min_scene=sp["min_scene"],
                pad_before=sp["pad_before"],
                pad_after=sp["pad_after"],
            )
            segs = [sg for tr_ in transcripts for sg in (tr_.get("segments") or [])]
            _speakers = batches.voice_labels(roles)
            tr_pairs = [(spk, tr_.get("segments") or []) for spk, tr_ in zip(_speakers, transcripts)]
            scene_list = scenes_mod.adjust_boundaries(
                scene_list, [(float(x.get("start", 0)), float(x.get("end", 0))) for x in segs], info["duration"]
            )
            scene_list = scenes_mod.shift_boundaries_to_quiet(scene_list, game_db)
            feats_list = None
            if feat_enabled:
                try:
                    prep = feat_mod.prepare_scene_context(
                        tr_pairs, vad.get("per_track"), voice_envs, game_db, motion_vals, motion_fps
                    )
                    feats_list = [
                        feat_mod.scene_features(
                            sc, tr_pairs, vad.get("per_track"), voice_envs, game_db, motion_vals, motion_fps, prep=prep
                        )
                        for sc in scene_list
                    ]
                except media.Cancelled:
                    raise
                except Exception:
                    feats_list = None
            media.check_cancel(cancel)
            pipeline.replace_scenes(file_id, scene_list, feats_list)

            # 6) оценка сцен (S3)
            media.check_cancel(cancel)
            progress("rate", 64, "Оценка сцен")
            rating_error = None
            try:
                rating_error = rating.rate_file(
                    file_id,
                    force=False,
                    progress_cb=lambda frac: progress("rate", 64 + 34 * frac, "Оценка сцен через LLM"),
                    cancel_event=cancel,
                )
            except media.Cancelled:
                raise
            except Exception as e:
                rating_error = f"Ошибка оценки сцен: {e}"
            media.check_cancel(cancel)
            if rating_error:
                db.execute("UPDATE files SET rating_error=? WHERE id=? AND status='analyzing'", (rating_error, file_id))

            pipeline.apply_autoselect(batch["id"], cancel_event=cancel)
            media.check_cancel(cancel)
            db.execute(
                "UPDATE files SET status='ready', stage='', stage_detail='', progress=100, error=NULL "
                "WHERE id=? AND status='analyzing'",
                (file_id,),
            )
            if db.query_one("SELECT id FROM files WHERE id=? AND status='ready'", (file_id,)):
                if scene_list and scene_list[0].get("no_speech"):
                    db.log_event(batch["id"], f"{f['name']}: речь не найдена · сделана одна сцена на весь файл", "warn")
                db.log_event(batch["id"], f"Анализ завершён: {f['name']} · сцен: {len(scene_list)}")
                notify.notify("analysis_done", name=f["name"], n=len(scene_list))
        except media.Cancelled:
            if self._is_latest_file(cancel_event, file_id):
                still = db.query_one("SELECT status FROM files WHERE id=?", (file_id,))
                if still is None:
                    shutil.rmtree(wd, ignore_errors=True)
                elif still["status"] == "analyzing":
                    db.execute("DELETE FROM scenes WHERE file_id=?", (file_id,))
                    db.execute(
                        "UPDATE files SET status='cancelled', stage='', stage_detail='', progress=0, error=NULL "
                        "WHERE id=? AND status='analyzing'",
                        (file_id,),
                    )
                    if db.query_one("SELECT id FROM batches WHERE id=?", (f["batch_id"],)):
                        db.log_event(f["batch_id"], f"Анализ отменён: {f['name']}", "warn")
        except Exception as e:
            if self._is_latest_file(cancel_event, file_id):
                still = db.query_one("SELECT id, batch_id, status FROM files WHERE id=?", (file_id,))
                if still is None:
                    shutil.rmtree(wd, ignore_errors=True)
                elif still["status"] == "analyzing":
                    db.execute("DELETE FROM scenes WHERE file_id=?", (file_id,))
                    db.execute(
                        "UPDATE files SET status='error', stage='', stage_detail='', progress=0, error=? "
                        "WHERE id=? AND status='analyzing'",
                        (str(e), file_id),
                    )
                    if db.query_one("SELECT id FROM batches WHERE id=?", (f["batch_id"],)):
                        db.log_event(f["batch_id"], f"Ошибка анализа «{f['name']}»: {e}", "error")
                    notify.notify("analysis_error", name=f["name"], err=str(e)[:120])
                    traceback.print_exc()
        finally:
            try:
                if db.query_one("SELECT id FROM files WHERE id=?", (file_id,)):
                    refresh_batch_status(f["batch_id"])
                b2 = db.query_one("SELECT name, status FROM batches WHERE id=?", (f["batch_id"],))
                if b2 and b2["status"] == "review" and not cancel.is_set():
                    self._maybe_rerank(f["batch_id"], cancel)
                    if batch.get("status") == "analyzing" and not cancel.is_set():
                        notify.notify("batch_ready", name=b2["name"] or f["name"])
            except Exception:
                pass

    def _maybe_rerank(self, batch_id: int, cancel_event=None):
        try:
            if cancel_event is not None and cancel_event.is_set():
                return
            if not db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                return
            files = db.query("SELECT status FROM files WHERE batch_id=?", (batch_id,))
            if not files or any(f["status"] in ("pending", "analyzing") for f in files):
                return
            if not any(f["status"] == "ready" for f in files):
                return
            err = rating.rerank_batch(batch_id, cancel_event=cancel_event)
            if err:
                if db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                    db.log_event(batch_id, err, "warn")
                return
            pipeline.apply_autoselect(batch_id, cancel_event=cancel_event)
        except media.Cancelled:
            pass
        except Exception:
            traceback.print_exc()

    # ---------- повторная оценка ----------

    def rate_job(self, batch_id: int, file_id=None, force: bool = False, cancel_event=None, only_unscored: bool = False):
        cancel = self._token(cancel_event)
        b = db.query_one("SELECT * FROM batches WHERE id=?", (batch_id,))
        if not b or b["status"] == "archived":
            return
        # server.batch_rate already marks targets as analyzing/rate, so claim exactly those
        if file_id is not None:
            files = db.query(
                "SELECT * FROM files WHERE id=? AND batch_id=? AND status='analyzing' AND stage='rate'",
                (file_id, batch_id),
            )
        else:
            files = db.query(
                "SELECT * FROM files WHERE batch_id=? AND status='analyzing' AND stage='rate' ORDER BY order_idx, id",
                (batch_id,),
            )
        for f in files:
            if cancel.is_set():
                break
            if not f.get("duration"):
                continue
            if not db.query_one("SELECT id FROM files WHERE id=?", (f["id"],)):
                continue
            fid = f["id"]
            ftok = self._new_token("rate", batch_id, fid)
            fcancel = media.CancelToken(cancel, ftok)
            db.execute(
                "UPDATE files SET status='analyzing', stage='rate', stage_detail='Оценка сцен', progress=0, rating_error=NULL "
                "WHERE id=? AND status='analyzing'",
                (fid,),
            )
            try:
                if cancel.is_set():
                    raise media.Cancelled()

                def cb(frac, fid=fid):
                    if not fcancel.is_set():
                        db.execute(
                            "UPDATE files SET progress=? WHERE id=? AND status='analyzing'",
                            (round(64 + 34 * frac, 1), fid),
                        )

                media.check_cancel(fcancel)
                err = rating.rate_file(
                    fid, force=force, progress_cb=cb, cancel_event=fcancel, only_unscored=only_unscored
                )
                media.check_cancel(fcancel)
                if err:
                    db.execute("UPDATE files SET rating_error=? WHERE id=? AND status='analyzing'", (err, fid))
                if not only_unscored:
                    pipeline.apply_autoselect(batch_id, cancel_event=fcancel)
                    media.check_cancel(fcancel)
                db.execute(
                    "UPDATE files SET status='ready', stage='', stage_detail='', progress=100 "
                    "WHERE id=? AND status='analyzing'",
                    (fid,),
                )
                if db.query_one("SELECT id FROM files WHERE id=? AND status='ready'", (fid,)):
                    if db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                        db.log_event(
                            batch_id,
                            f"Сцены оценены: {f['name']}" if only_unscored else f"Сцены оценены заново: {f['name']}",
                        )
                    notify.notify("rating_done", name=f["name"])
            except media.Cancelled:
                db.execute(
                    "UPDATE files SET status='ready', stage='', stage_detail='', progress=100 "
                    "WHERE id=? AND status='analyzing' AND stage='rate'",
                    (fid,),
                )
                try:
                    refresh_batch_status(batch_id)
                except Exception:
                    pass
                if cancel.is_set():
                    break
            except Exception as e:
                if db.query_one("SELECT id FROM files WHERE id=?", (fid,)):
                    db.execute(
                        "UPDATE files SET status='error', stage='', stage_detail='', progress=0, error=? "
                        "WHERE id=? AND status='analyzing'",
                        (f"Ошибка оценки сцен: {e}", fid),
                    )
                    if db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                        db.log_event(batch_id, f"Ошибка оценки «{f['name']}»: {e}", "error")
                    traceback.print_exc()
            finally:
                self._release_token(ftok, batch_id, fid)
        try:
            if cancel.is_set():
                return
            if not db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                return
            files = db.query("SELECT status FROM files WHERE batch_id=?", (batch_id,))
            if not only_unscored and files and not any(f["status"] in ("pending", "analyzing") for f in files):
                self._maybe_rerank(batch_id, cancel)
        except Exception:
            traceback.print_exc()
        finally:
            try:
                refresh_batch_status(batch_id)
            except Exception:
                pass

    # ---------- пересборка сцен и авто-отбор ----------

    def select_job(self, batch_id: int, resegment: bool = False, reset_user: bool = False,
                   reapply_ratings: bool = False, task=None, cancel_event=None):
        cancel = self._token(cancel_event)
        b = db.query_one("SELECT id, status, pending_task FROM batches WHERE id=?", (batch_id,))
        if not b:
            return
        if b["status"] == "archived":
            if task is not None:
                db.execute(
                    "UPDATE batches SET pending_task=CASE WHEN pending_task=? THEN '' ELSE pending_task END WHERE id=?",
                    (task, batch_id),
                )
            return
        if task is not None and b["pending_task"] != task:
            return

        def report(detail, pct):
            if cancel.is_set() or b["status"] in ("rendering", "archived"):
                return
            db.execute(
                "UPDATE batches SET stage='select', stage_detail=?, progress=? WHERE id=?",
                (detail, round(max(0.0, min(100.0, float(pct))), 1), batch_id),
            )

        try:
            media.check_cancel(cancel)
            report("Пересборка сцен" if resegment else "Подбор сцен", 1)
            if reapply_ratings:
                files = db.query(
                    "SELECT id FROM files WHERE batch_id=? AND status='ready' ORDER BY order_idx, id", (batch_id,)
                )
                for i, f in enumerate(files):
                    media.check_cancel(cancel)
                    rating.apply_cached_ratings(f["id"], cancel_event=cancel)
                    report(f"Пересчёт оценок: файл {i + 1} из {len(files)}", 2 + 8 * (i + 1) / max(1, len(files)))
            media.check_cancel(cancel)
            if resegment:
                pipeline.resegment_batch(
                    batch_id,
                    reset_user=reset_user,
                    progress_cb=lambda frac, detail: report(detail, 10 + 80 * frac),
                    cancel_event=cancel,
                )
            else:
                report("Авто-отбор сцен", 5)
                pipeline.apply_autoselect(
                    batch_id,
                    reset_user=reset_user,
                    progress_cb=lambda frac: report("Авто-отбор сцен", 5 + 90 * frac),
                    cancel_event=cancel,
                )
            media.check_cancel(cancel)
            report("Готово", 100)
        except media.Cancelled:
            pass
        except Exception as e:
            if db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                traceback.print_exc()
                db.log_event(batch_id, f"Ошибка подбора сцен: {e}", "error")
        finally:
            if task is not None:
                # если за время работы успели поставить следующую задачу, stage не сбрасываем
                db.execute(
                    "UPDATE batches SET "
                    "stage=CASE WHEN pending_task=? THEN '' ELSE stage END, "
                    "stage_detail=CASE WHEN pending_task=? THEN '' ELSE stage_detail END, "
                    "progress=CASE WHEN pending_task=? THEN 0 ELSE progress END, "
                    "pending_task=CASE WHEN pending_task=? THEN '' ELSE pending_task END "
                    "WHERE id=?",
                    (task, task, task, task, batch_id),
                )
            else:
                db.execute("UPDATE batches SET stage='', stage_detail='', progress=0 WHERE id=?", (batch_id,))

    # ---------- сборка итога ----------

    def _file_lufs(self, f: dict, tracks=None, cancel_event=None) -> dict:
        media.check_cancel(cancel_event)
        tracks = list(tracks) if tracks is not None else batches.active_tracks(f)
        wd = pipeline.workdir(f["id"])
        wd.mkdir(parents=True, exist_ok=True)
        p = wd / "lufs.json"
        sig = f"{f['size']}:{f['mtime']}:{','.join(str(i) for i in tracks)}"
        data = {}
        if p.exists():
            try:
                data = json.loads(p.read_text("utf-8"))
            except Exception:
                data = {}
        if data.get("sig") != sig:
            data = {"sig": sig, "lufs": {}}
            for i in tracks:
                media.check_cancel(cancel_event)
                data["lufs"][str(i)] = media.measure_lufs(f["path"], i, cancel_event=cancel_event)
            media.check_cancel(cancel_event)
            p.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
        return data.get("lufs") or {}

    def _file_audio_args(self, f: dict, lufs: dict, fallback_gains, game_offset: float):
        roles = batches.file_roles(f)
        if "voice" not in roles:
            raise media.MediaError(f"Файл «{f.get('name') or f.get('id')}»: не назначена дорожка «Голос»")
        tracks = [i for i, r in enumerate(roles) if r in ("voice", "app")]
        sliders = batches.file_gains(f, fallback=fallback_gains)
        gains = []
        for i in tracks:
            m = lufs.get(str(i))
            if m is None or m < -60:
                gains.append(0.0)
            else:
                target = -20.0 if roles[i] == "voice" else -20.0 - game_offset
                g = target - m + (sliders[i] if i < len(sliders) else 0.0)
                gains.append(max(-30.0, min(30.0, g)))
        return roles, tracks, gains, sliders

    def _batch_output_dir(self, b: dict, batch_id: int) -> Path:
        if b.get("output_dir"):
            return Path(b["output_dir"])
        root = settings.output_root()
        raw = (b["name"] or "Партия").strip()
        safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", raw).strip(" .") or "Партия"
        other = db.query("SELECT output_dir FROM batches WHERE output_dir IS NOT NULL AND id<>?", (batch_id,))
        used = {os.path.normcase(str(Path(r["output_dir"]))) for r in other}
        base = root / safe
        cand = base
        i = 1
        while True:
            s = str(cand)
            if os.path.normcase(s) not in used and (not cand.exists() or not any(cand.iterdir())):
                break
            i += 1
            cand = Path(f"{base}-{i}")
        db.execute("UPDATE batches SET output_dir=? WHERE id=?", (str(cand), batch_id))
        return cand

    def render_job(self, batch_id: int, cancel_event=None):
        cancel = self._token(cancel_event)
        b = db.query_one("SELECT * FROM batches WHERE id=?", (batch_id,))
        if not b:
            return
        if cancel.is_set():
            db.execute(
                "UPDATE batches SET status='review', stage='', stage_detail='', progress=0 WHERE id=? AND status='rendering'",
                (batch_id,),
            )
            if db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                db.log_event(batch_id, "Сборка отменена", "warn")
            notify.notify("render_cancelled", name=b["name"] or "-")
            return
        tmp = paths.TMP_DIR / f"render_{batch_id}_{int(time.time())}"
        tmp.mkdir(parents=True, exist_ok=True)
        tmp_final = None
        try:
            files = db.query("SELECT * FROM files WHERE batch_id=? ORDER BY order_idx, id", (batch_id,))
            ready = [f for f in files if f["status"] == "ready"]
            hook_cfg = settings.get_app_settings().get("hook_trim") or {}
            plan = []
            for f in ready:
                scs = db.query("SELECT * FROM scenes WHERE file_id=? ORDER BY idx", (f["id"],))
                seld = []
                for sc in scs:
                    keep = sc["keep_user"] if sc["keep_user"] is not None else sc["keep_auto"]
                    if keep:
                        seld.append(
                            {
                                "id": sc["id"],
                                "start": sc["start_sec"],
                                "end": sc["end_sec"],
                                "duration": sc["duration"],
                                "title": sc.get("title") or "",
                                "summary": sc.get("summary") or "",
                                "hook": sc.get("hook"),
                                "hook_start": sc.get("hook_start"),
                                "hook_end": sc.get("hook_end"),
                                "type": sc.get("type"),
                                "score": sc.get("score"),
                            }
                        )
                for c in scenes_mod.selected_clips(seld, hook_cfg):
                    plan.append((f, c))
            if not plan:
                raise media.MediaError("Нет выбранных сцен для сборки")
            for f in ready:
                p = Path(f["path"])
                if not p.is_file():
                    raise media.MediaError(f"Исходник не найден: {p}")
                stt = p.stat()
                if stt.st_size != f["size"] or abs(stt.st_mtime - f["mtime"]) > 1.5:
                    raise media.MediaError(f"Исходник «{f['name']}» изменился на диске · перезапустите его анализ")

            bset = settings.batch_settings(b)
            sound = bset["sound"]
            fallback_gains = [float(x) for x in (sound.get("gains_db") or [])]
            fade = float(sound.get("fade_seconds") if sound.get("fade_seconds") is not None else 0.1)
            game_offset = float(sound.get("game_offset_db") if sound.get("game_offset_db") is not None else 8.0)
            norm_i = float(sound.get("loudnorm_i") if sound.get("loudnorm_i") is not None else -16.0)
            app_s = settings.get_app_settings()
            presets = settings.quality_presets()
            preset = presets.get(b["quality_preset"], presets["quality"])
            cq = int(preset["cq"])
            rcfg = app_s.get("render") or {}
            encoder = media.probe_encoder()
            if encoder != "nvenc":
                db.log_event(batch_id, "NVENC недоступен · кодирую через libx264 (медленнее)", "warn")

            ref = plan[0][0]
            ref_fps = float(ref.get("fps") or 30.0) or 30.0
            ref_w, ref_h = int(ref.get("width") or 1920), int(ref.get("height") or 1080)
            mixed = any(
                abs(float(f.get("fps") or ref_fps) - ref_fps) > 0.01
                or int(f.get("width") or ref_w) != ref_w
                or int(f.get("height") or ref_h) != ref_h
                for f, _ in plan
            )
            if mixed:
                db.log_event(batch_id, f"Файлы разного разрешения/fps · привожу все клипы к {ref_w}×{ref_h} @ {ref_fps:.3f} fps")

            lufs_by_file = {}
            for f in ready:
                if any(ff["id"] == f["id"] for ff, _ in plan):
                    active = batches.active_tracks(f)
                    if "voice" not in batches.file_roles(f):
                        raise media.MediaError(f"Файл «{f['name']}»: не назначена дорожка «Голос»")
                    lufs_by_file[f["id"]] = self._file_lufs(f, active, cancel)

            total = len(plan)
            v_items, a_items, clips_meta = [], [], []
            final_t = 0.0
            cdir = editor.clips_dir(batch_id)
            cdir.mkdir(parents=True, exist_ok=True)
            for k, (f, c) in enumerate(plan, 1):
                media.check_cancel(cancel)
                db.execute(
                    "UPDATE batches SET stage='render', stage_detail=?, progress=? WHERE id=?",
                    (
                        f"Клип {k} из {total}: {f['name']} {scenes_mod.hms(c['start'])}–{scenes_mod.hms(c['end'])}",
                        round((k - 1) / total * 90, 1),
                        batch_id,
                    ),
                )
                fps = ref_fps if mixed else float(f.get("fps") or ref_fps)
                n = max(1, round((c["end"] - c["start"]) * fps))
                dur = n / fps
                lufs = lufs_by_file.get(f["id"], {})
                roles, tracks, gains, _sliders = self._file_audio_args(f, lufs, fallback_gains, game_offset)
                color_tags = None
                try:
                    color_tags = json.loads((pipeline.workdir(f["id"]) / "probe.json").read_text("utf-8")).get("color_tags")
                except Exception:
                    color_tags = None
                vf = None
                if mixed:
                    vf = (
                        f"scale={ref_w}:{ref_h}:force_original_aspect_ratio=decrease,"
                        f"pad={ref_w}:{ref_h}:(ow-iw)/2:(oh-ih)/2,fps={ref_fps:.6f}"
                    )
                key = editor.make_clip_sig(f, c["start"], c["end"], fps, cq, encoder, fade, gains, tracks, vf, color_tags, rcfg)
                v_cached = editor.clip_file(batch_id, key, "v")
                w_cached = editor.clip_file(batch_id, key, "a")
                if not (
                    v_cached.exists() and w_cached.exists()
                    and v_cached.stat().st_size > 0 and w_cached.stat().st_size > 0
                ):
                    v = tmp / f"v{k:04d}.mp4"
                    w = tmp / f"a{k:04d}.wav"

                    def clip_progress(frac, k=k):
                        db.execute(
                            "UPDATE batches SET progress=? WHERE id=?",
                            (round(((k - 1) + frac) / total * 90, 1), batch_id),
                        )

                    media.render_clip(
                        f["path"], c["start"], c["end"], fps, n, tracks, gains, cq, v, w, fade,
                        encoder, color_tags, vf, clip_progress, cancel, rcfg,
                    )
                    media.check_cancel(cancel)
                    if not db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                        raise media.Cancelled()
                    os.replace(v, v_cached)
                    os.replace(w, w_cached)
                else:
                    db.execute(
                        "UPDATE batches SET progress=? WHERE id=?",
                        (round(k / total * 90, 1), batch_id),
                    )
                v_items.append((v_cached, dur))
                a_items.append((w_cached, dur))
                clips_meta.append(
                    {
                        "file": f["name"],
                        "file_id": f["id"],
                        "source_start": c["start"],
                        "source_end": c["end"],
                        "final_start": round(final_t, 3),
                        "duration": round(dur, 3),
                        "title": c["title"],
                        "summary": c.get("summary") or "",
                        "type": c.get("type"),
                        "score": c.get("score"),
                        "hook": c.get("hook"),
                        "scene_ids": c["scene_ids"],
                        "clip_key": key,
                        "trimmed": bool(c.get("trimmed")),
                    }
                )
                final_t += dur

            db.execute(
                "UPDATE batches SET stage='concat', stage_detail='Склейка звука', progress=90 WHERE id=?",
                (batch_id,),
            )
            mix_wav = tmp / "mix.wav"
            media.concat_audio(a_items, mix_wav, tmp / "a.txt", cancel_event=cancel)
            media.check_cancel(cancel)
            db.execute(
                "UPDATE batches SET stage='loudnorm', stage_detail='Нормализация громкости', progress=93 WHERE id=?",
                (batch_id,),
            )
            ln = media.measure_loudnorm(mix_wav, norm_i, cancel_event=cancel)
            media.check_cancel(cancel)
            db.execute(
                "UPDATE batches SET stage='finalize', stage_detail='Финальная сборка', progress=96 WHERE id=?",
                (batch_id,),
            )
            b_now = db.query_one("SELECT * FROM batches WHERE id=?", (batch_id,))
            if not b_now:
                raise media.Cancelled()
            out_dir = self._batch_output_dir(b_now, batch_id)
            out_dir.mkdir(parents=True, exist_ok=True)
            tmp_final = out_dir / "final.tmp.mp4"
            media.assemble_final(
                v_items, mix_wav, tmp_final, tmp / "v.txt", ln, norm_i,
                audio_bitrate=str(rcfg.get("audio_bitrate") or "256k"), cancel_event=cancel,
            )
            media.check_cancel(cancel)
            if not db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                raise media.Cancelled()
            editor.replace_retry(tmp_final, out_dir / "final.mp4")
            tmp_final = None
            if not db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                raise media.Cancelled()

            meta = {
                "batch": b["name"],
                "generated_at": db.now(),
                "total_duration": round(final_t, 3),
                "clips": clips_meta,
                "params": {
                    "fps": ref_fps,
                    "mixed": mixed,
                    "ref_w": ref_w,
                    "ref_h": ref_h,
                    "cq": cq,
                    "encoder": encoder,
                    "audio_bitrate": str(rcfg.get("audio_bitrate") or "256k"),
                    "loudnorm_i": norm_i,
                    "render": {k: rcfg.get(k) for k in ("nvenc_preset", "lookahead", "maxrate", "bufsize")},
                    "sound": {
                        "gains_db": fallback_gains,
                        "fade_seconds": fade,
                        "game_offset_db": game_offset,
                        "loudnorm_i": norm_i,
                    },
                },
            }
            (out_dir / "scenes.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), "utf-8")
            editor.prune_clips(batch_id, [c["clip_key"] for c in clips_meta if c.get("clip_key")])
            editor.clear_derived(batch_id)
            try:
                old_desc = out_dir / "description.txt"
                if old_desc.exists():
                    old_desc.unlink()
            except Exception:
                pass
            db.execute(
                "UPDATE batches SET status='done', stage='', stage_detail='', progress=100, error=NULL, output_dir=?, "
                "updated_at=?, uploaded_at=NULL, upload_url=NULL WHERE id=?",
                (str(out_dir), db.now(), batch_id),
            )
            db.log_event(batch_id, f"Итог собран: {out_dir / 'final.mp4'} · клипов: {total}, {final_t / 60:.1f} мин")
            notify.notify("render_done", name=b["name"] or "-", minutes=f"{final_t / 60:.1f}", size=int((out_dir / "final.mp4").stat().st_size))
        except media.Cancelled:
            shutil.rmtree(tmp, ignore_errors=True)
            if tmp_final is not None:
                try:
                    tmp_final.unlink(missing_ok=True)
                except Exception:
                    pass
            if db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                db.execute(
                    "UPDATE batches SET status='review', stage='', stage_detail='', progress=0 WHERE id=? AND status='rendering'",
                    (batch_id,),
                )
                db.log_event(batch_id, "Сборка отменена", "warn")
                notify.notify("render_cancelled", name=b["name"] or "-")
        except Exception as e:
            shutil.rmtree(tmp, ignore_errors=True)
            if tmp_final is not None:
                try:
                    tmp_final.unlink(missing_ok=True)
                except Exception:
                    pass
            if db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                db.execute(
                    "UPDATE batches SET status='review', stage='', stage_detail='', progress=0, error=? WHERE id=?",
                    (str(e), batch_id),
                )
                db.log_event(batch_id, f"Ошибка сборки: {e}", "error")
                notify.notify("render_error", name=b["name"] or "-", err=str(e)[:120])
                traceback.print_exc()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    # ---------- пересборка итога из редактора ----------

    def editor_render_job(self, batch_id: int, payload: dict, cancel_event=None):
        cancel = self._token(cancel_event)
        b = db.query_one("SELECT * FROM batches WHERE id=?", (batch_id,))
        if not b:
            return
        prev = payload.get("prev") or {}
        prev_status = prev.get("status") or "done"
        prev_uploaded_at = prev.get("uploaded_at")
        prev_upload_url = prev.get("upload_url")

        def restore(error=None):
            if not db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                return
            db.execute(
                "UPDATE batches SET status=?, stage='', stage_detail='', progress=0, error=?, uploaded_at=?, upload_url=?, updated_at=? WHERE id=?",
                (prev_status, error, prev_uploaded_at, prev_upload_url, db.now(), batch_id),
            )

        if cancel.is_set():
            if db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                restore()
                db.log_event(batch_id, "Пересборка из редактора отменена", "warn")
                notify.notify("render_cancelled", name=b["name"] or "-")
            return
        out_dir = Path(b["output_dir"]) if b.get("output_dir") else None
        tmp = paths.TMP_DIR / f"edit_{batch_id}_{int(time.time())}"
        tmp.mkdir(parents=True, exist_ok=True)
        tmp_final = None
        try:
            if not out_dir or not (out_dir / "final.mp4").exists() or not (out_dir / "scenes.json").exists():
                raise media.MediaError("Нет собранного итога для пересборки")
            final = out_dir / "final.mp4"
            meta = json.loads((out_dir / "scenes.json").read_text("utf-8"))
            clips = meta.get("clips") or []
            if not clips:
                raise media.MediaError("В данных итога нет клипов")
            params = dict(meta.get("params") or {})
            app_s = settings.get_app_settings()
            bset = settings.batch_settings(b)
            bsound = dict(bset.get("sound") or {})
            sound = dict(params.get("sound") or {})
            for k, v in bsound.items():
                if sound.get(k) is None:
                    sound[k] = v
            fallback_gains = [float(x) for x in (sound.get("gains_db") or [])]
            fade = float(sound.get("fade_seconds") if sound.get("fade_seconds") is not None else 0.1)
            game_offset = float(sound.get("game_offset_db") if sound.get("game_offset_db") is not None else 8.0)
            norm_i = float(
                params.get("loudnorm_i")
                if params.get("loudnorm_i") is not None
                else (sound.get("loudnorm_i") if sound.get("loudnorm_i") is not None else -16.0)
            )
            presets = settings.quality_presets()
            cq = int(params.get("cq") or presets.get(b["quality_preset"], presets["quality"])["cq"])
            rcfg = params.get("render") or (app_s.get("render") or {})
            encoder = params.get("encoder") or media.probe_encoder()
            audio_bitrate = str(params.get("audio_bitrate") or rcfg.get("audio_bitrate") or "256k")
            try:
                finfo = media.probe(final)
            except Exception:
                finfo = {}
            ref_fps = float(params.get("fps") or finfo.get("fps") or 30.0) or 30.0
            mixed = bool(params.get("mixed"))
            ref_w = int(params.get("ref_w") or finfo.get("width") or 1920)
            ref_h = int(params.get("ref_h") or finfo.get("height") or 1080)
            files_rows = db.query("SELECT * FROM files WHERE batch_id=? ORDER BY order_idx, id", (batch_id,))
            files_by_id = {f["id"]: f for f in files_rows}
            files_by_name = {f["name"]: f for f in files_rows}
            files_order = {f["id"]: i for i, f in enumerate(files_rows)}
            cdir = editor.clips_dir(batch_id)
            cdir.mkdir(parents=True, exist_ok=True)

            def source_ok(f):
                if not f:
                    return False
                try:
                    p = Path(f["path"])
                    if not p.is_file():
                        return False
                    st = p.stat()
                    return st.st_size == f["size"] and abs(st.st_mtime - f["mtime"]) <= 1.5
                except Exception:
                    return False

            def file_gains(f):
                tracks = batches.active_tracks(f)
                lufs = self._file_lufs(f, tracks, cancel)
                _roles, tracks, gains, _sliders = self._file_audio_args(f, lufs, fallback_gains, game_offset)
                return tracks, gains

            def clip_vf(f):
                if not mixed:
                    return None
                return (
                    f"scale={ref_w}:{ref_h}:force_original_aspect_ratio=decrease,"
                    f"pad={ref_w}:{ref_h}:(ow-iw)/2:(oh-ih)/2,fps={ref_fps:.6f}"
                )

            def color_tags_of(f):
                try:
                    return json.loads((pipeline.workdir(f["id"]) / "probe.json").read_text("utf-8")).get("color_tags")
                except Exception:
                    return None

            def ensure_cached(f, start, end):
                """(key, v, a, duration): клип из кэша или нарезка из исходника."""
                media.check_cancel(cancel)
                tracks, gains = file_gains(f)
                vf = clip_vf(f)
                n = max(1, round((float(end) - float(start)) * ref_fps))
                key = editor.make_clip_sig(f, start, end, ref_fps, cq, encoder, fade, gains, tracks, vf, color_tags_of(f), rcfg)
                v = editor.clip_file(batch_id, key, "v")
                a = editor.clip_file(batch_id, key, "a")
                if not (v.exists() and a.exists() and v.stat().st_size > 0 and a.stat().st_size > 0):
                    if not source_ok(f):
                        raise media.MediaError(f"Нет кэша клипа и исходник «{f['name']}» недоступен или изменился")
                    tv = tmp / f"src_{key}_v.mp4"
                    ta = tmp / f"src_{key}_a.wav"
                    media.render_clip(
                        f["path"], start, end, ref_fps, n, tracks, gains, cq, tv, ta, fade,
                        encoder, color_tags_of(f), vf, None, cancel, rcfg,
                    )
                    media.check_cancel(cancel)
                    os.replace(tv, v)
                    os.replace(ta, a)
                return key, v, a, round(n / ref_fps, 3)

            clips_by_key = {c.get("clip_key"): c for c in clips if c.get("clip_key")}
            segs = [s for s in (payload.get("segments") or []) if isinstance(s, dict)]
            adds = []
            for x in payload.get("add") or []:
                try:
                    adds.append(int(x))
                except (TypeError, ValueError):
                    pass
            est_total = max(1, len(segs) + len(adds))
            step_no = 0
            items = []
            used_clip_objs = set()

            for seg in segs:
                uid = str(seg.get("uid") or "")
                clip = None
                if uid.startswith("i:"):
                    try:
                        idx = int(uid[2:])
                        if 0 <= idx < len(clips):
                            clip = clips[idx]
                    except ValueError:
                        clip = None
                elif uid:
                    clip = clips_by_key.get(uid)
                if clip is None:
                    continue
                clip_dur = float(clip.get("duration") or 0)
                try:
                    in_s = max(0.0, min(clip_dur, float(seg.get("in") or 0)))
                    out_raw = seg.get("out")
                    out_s = clip_dur if out_raw is None else max(in_s, min(clip_dur, float(out_raw)))
                except (TypeError, ValueError):
                    continue
                if clip_dur <= 0 or out_s - in_s < 0.5 / ref_fps:
                    continue
                media.check_cancel(cancel)
                step_no += 1
                db.execute(
                    "UPDATE batches SET stage='render', stage_detail=?, progress=? WHERE id=?",
                    (
                        f"Клип {min(step_no, est_total)} из {est_total}: {(clip.get('title') or '')[:60]}",
                        round((step_no - 1) / est_total * 70, 1),
                        batch_id,
                    ),
                )
                used_clip_objs.add(id(clip))
                f = files_by_id.get(clip.get("file_id")) or files_by_name.get(clip.get("file"))
                key0 = clip.get("clip_key")
                full = in_s <= 0.5 / ref_fps and out_s >= clip_dur - 0.5 / ref_fps
                meta_clip = {
                    "file": clip.get("file") or (f["name"] if f else ""),
                    "file_id": clip.get("file_id") or (f["id"] if f else None),
                    "source_start": round(float(clip.get("source_start") or 0) + in_s, 3),
                    "source_end": round(float(clip.get("source_start") or 0) + out_s, 3),
                    "title": clip.get("title") or "",
                    "summary": clip.get("summary") or "",
                    "scene_ids": list(clip.get("scene_ids") or []),
                    "type": clip.get("type"),
                    "score": clip.get("score"),
                    "hook": clip.get("hook"),
                    "trimmed": bool(clip.get("trimmed")),
                    "added": False,
                    "cut_of": None,
                    "cut_in": 0.0,
                    "cut_out": 0.0,
                }
                base_v = editor.clip_file(batch_id, key0, "v") if key0 else None
                base_a = editor.clip_file(batch_id, key0, "a") if key0 else None
                base_ok = bool(
                    key0 and base_v.exists() and base_a.exists()
                    and base_v.stat().st_size > 0 and base_a.stat().st_size > 0
                )
                if full and base_ok:
                    key_use, v, a, dur = key0, base_v, base_a, clip_dur
                elif full and f is not None and source_ok(f):
                    key_use, v, a, dur = ensure_cached(f, float(clip.get("source_start") or 0), float(clip.get("source_end") or 0))
                elif base_ok:
                    pk = editor.make_piece_sig(key0, in_s, out_s, ref_fps, cq, encoder, rcfg)
                    pv = editor.clip_file(batch_id, pk, "v")
                    pa = editor.clip_file(batch_id, pk, "a")
                    if not (pv.exists() and pa.exists() and pv.stat().st_size > 0 and pa.stat().st_size > 0):
                        tv = tmp / f"pc_{pk}_v.mp4"
                        ta = tmp / f"pc_{pk}_a.wav"
                        editor.cut_piece(base_v, base_a, in_s, out_s, ref_fps, cq, encoder, rcfg, tv, ta, cancel_event=cancel)
                        media.check_cancel(cancel)
                        os.replace(tv, pv)
                        os.replace(ta, pa)
                    n0 = int(round(in_s * ref_fps))
                    n1 = max(n0 + 1, int(round(out_s * ref_fps)))
                    key_use, v, a, dur = pk, pv, pa, round((n1 - n0) / ref_fps, 3)
                    meta_clip["cut_of"] = key0
                    meta_clip["cut_in"] = round(in_s, 3)
                    meta_clip["cut_out"] = round(out_s, 3)
                elif f is not None and source_ok(f):
                    key_use, v, a, dur = ensure_cached(f, meta_clip["source_start"], meta_clip["source_end"])
                    if not full and key0:
                        meta_clip["cut_of"] = key0
                        meta_clip["cut_in"] = round(in_s, 3)
                        meta_clip["cut_out"] = round(out_s, 3)
                else:
                    raise media.MediaError(
                        f"Нет кэша клипа «{(clip.get('title') or '')[:40]}» и исходник недоступен · пересоберите итог целиком"
                    )
                meta_clip["clip_key"] = key_use
                order_idx = files_order.get(f["id"], 10 ** 6) if f else 10 ** 6
                items.append(
                    {
                        "v": v, "a": a, "dur": dur, "meta": meta_clip,
                        "sort": (order_idx, float(meta_clip["source_start"]), 0),
                    }
                )

            hook_cfg = app_s.get("hook_trim") or {}
            for sid in adds:
                sc = db.query_one("SELECT * FROM scenes WHERE id=?", (sid,))
                if not sc:
                    raise media.MediaError(f"Сцена #{sid} не найдена")
                f = files_by_id.get(sc["file_id"])
                if not f:
                    raise media.MediaError(f"Файл сцены #{sid} не найден в видео")
                if not source_ok(f):
                    raise media.MediaError(f"Исходник «{f['name']}» недоступен или изменился · нельзя добавить сцену")
                media.check_cancel(cancel)
                step_no += 1
                db.execute(
                    "UPDATE batches SET stage='render', stage_detail=?, progress=? WHERE id=?",
                    (
                        f"Добавляю сцену: {(sc.get('title') or '')[:60]}",
                        round((step_no - 1) / est_total * 70, 1),
                        batch_id,
                    ),
                )
                seld = [
                    {
                        "id": sc["id"], "start": sc["start_sec"], "end": sc["end_sec"], "duration": sc["duration"],
                        "title": sc.get("title") or "", "summary": sc.get("summary") or "",
                        "hook": sc.get("hook"), "hook_start": sc.get("hook_start"), "hook_end": sc.get("hook_end"),
                        "type": sc.get("type"), "score": sc.get("score"),
                    }
                ]
                cl = scenes_mod.selected_clips(seld, hook_cfg)[0]
                key_use, v, a, dur = ensure_cached(f, float(cl["start"]), float(cl["end"]))
                meta_clip = {
                    "file": f["name"],
                    "file_id": f["id"],
                    "source_start": round(float(cl["start"]), 3),
                    "source_end": round(float(cl["end"]), 3),
                    "title": cl.get("title") or "",
                    "summary": cl.get("summary") or "",
                    "scene_ids": [sc["id"]],
                    "type": sc.get("type"),
                    "score": sc.get("score"),
                    "hook": sc.get("hook"),
                    "trimmed": bool(cl.get("trimmed")),
                    "added": True,
                    "cut_of": None,
                    "cut_in": 0.0,
                    "cut_out": 0.0,
                    "clip_key": key_use,
                }
                items.append(
                    {
                        "v": v, "a": a, "dur": dur, "meta": meta_clip,
                        "sort": (files_order.get(f["id"], 10 ** 6), float(cl["start"]), 1),
                    }
                )

            if not items:
                raise media.MediaError("Не осталось ни одного куска итога")
            items.sort(key=lambda it: it["sort"])

            v_items, a_items, clips_meta = [], [], []
            final_t = 0.0
            for it in items:
                m = it["meta"]
                m["final_start"] = round(final_t, 3)
                m["duration"] = round(it["dur"], 3)
                v_items.append((it["v"], it["dur"]))
                a_items.append((it["a"], it["dur"]))
                clips_meta.append(m)
                final_t += it["dur"]

            media.check_cancel(cancel)
            if not db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                raise media.Cancelled()
            db.execute("UPDATE batches SET stage='concat', stage_detail='Склейка звука', progress=76 WHERE id=?", (batch_id,))
            mix_wav = tmp / "mix.wav"
            media.concat_audio(a_items, mix_wav, tmp / "a.txt", cancel_event=cancel)
            media.check_cancel(cancel)
            db.execute("UPDATE batches SET stage='loudnorm', stage_detail='Нормализация громкости', progress=84 WHERE id=?", (batch_id,))
            ln = media.measure_loudnorm(mix_wav, norm_i, cancel_event=cancel)
            media.check_cancel(cancel)
            db.execute("UPDATE batches SET stage='finalize', stage_detail='Финальная сборка', progress=92 WHERE id=?", (batch_id,))
            tmp_final = out_dir / "final.tmp.mp4"
            media.assemble_final(
                v_items, mix_wav, tmp_final, tmp / "v.txt", ln, norm_i,
                audio_bitrate=audio_bitrate, cancel_event=cancel,
            )
            media.check_cancel(cancel)
            if not db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                raise media.Cancelled()

            _apply_editor_final(out_dir, final, tmp_final, bool(payload.get("save_prev", True)))
            tmp_final = None

            params2 = {
                "fps": ref_fps,
                "mixed": mixed,
                "ref_w": ref_w,
                "ref_h": ref_h,
                "cq": cq,
                "encoder": encoder,
                "audio_bitrate": audio_bitrate,
                "loudnorm_i": norm_i,
                "render": rcfg,
                "sound": {
                    "gains_db": fallback_gains,
                    "fade_seconds": fade,
                    "game_offset_db": game_offset,
                    "loudnorm_i": norm_i,
                },
            }
            meta2 = {
                "batch": b["name"],
                "generated_at": db.now(),
                "total_duration": round(final_t, 3),
                "clips": clips_meta,
                "params": params2,
            }
            (out_dir / "scenes.json").write_text(json.dumps(meta2, ensure_ascii=False, indent=1), "utf-8")
            try:
                old_desc = out_dir / "description.txt"
                if old_desc.exists():
                    old_desc.unlink()
            except Exception:
                pass
            editor.prune_clips(batch_id, [c["clip_key"] for c in clips_meta if c.get("clip_key")])
            editor.clear_derived(batch_id)
            if not db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                raise media.Cancelled()

            with db.tx() as c:
                for cl in clips:
                    if id(cl) in used_clip_objs:
                        continue
                    for sid in cl.get("scene_ids") or []:
                        c.execute("UPDATE scenes SET keep_user=0 WHERE id=?", (sid,))
                for it in items:
                    for sid in it["meta"].get("scene_ids") or []:
                        c.execute("UPDATE scenes SET keep_user=1 WHERE id=?", (sid,))
            db.execute(
                "UPDATE batches SET status='done', stage='', stage_detail='', progress=100, error=NULL, output_dir=?, "
                "updated_at=?, uploaded_at=NULL, upload_url=NULL WHERE id=?",
                (str(out_dir), db.now(), batch_id),
            )
            db.log_event(batch_id, f"Итог пересобран из редактора · клипов: {len(clips_meta)}, {final_t / 60:.1f} мин")
            if prev_status == "uploaded":
                db.log_event(batch_id, "Статус «Опубликовано» сброшен: итог изменился", "warn")
            notify.notify("render_done", name=b["name"] or "-", minutes=f"{final_t / 60:.1f}", size=int(final.stat().st_size))
        except media.Cancelled:
            try:
                if tmp_final is not None:
                    tmp_final.unlink(missing_ok=True)
            except Exception:
                pass
            if db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                restore()
                db.log_event(batch_id, "Пересборка из редактора отменена", "warn")
                notify.notify("render_cancelled", name=b["name"] or "-")
        except Exception as e:
            try:
                if tmp_final is not None:
                    tmp_final.unlink(missing_ok=True)
            except Exception:
                pass
            if db.query_one("SELECT id FROM batches WHERE id=?", (batch_id,)):
                restore(str(e))
                db.log_event(batch_id, f"Ошибка пересборки из редактора: {e}", "error")
                notify.notify("render_error", name=b["name"] or "-", err=str(e)[:120])
                traceback.print_exc()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


worker = Worker()
