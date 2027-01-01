'use strict';

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])).replace(/\s*—\s*/g, ' · ').replace(/—/g, '-');
}

async function api(method, url, body) {
  const opt = { method, headers: {} };
  if (body !== undefined) {
    opt.headers['Content-Type'] = 'application/json';
    opt.body = JSON.stringify(body);
  }
  const res = await fetch(url, opt);
  let data = null;
  try { data = await res.json(); } catch (e) { /* not json */ }
  if (!res.ok) {
    let msg = data && (data.detail || data.message);
    if (msg && typeof msg !== 'string') msg = JSON.stringify(msg);
    throw new Error(msg || `HTTP ${res.status}`);
  }
  return data;
}

// ---------- icons (lucide-style, stroke currentColor) ----------

const ICONS = {
  plus: '<path d="M12 5v14M5 12h14"/>',
  x: '<path d="M18 6 6 18M6 6l12 12"/>',
  minus: '<path d="M5 12h14"/>',
  square: '<rect x="5" y="5" width="14" height="14" rx="2"/>',
  restore: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M4 16V6a2 2 0 0 1 2-2h10"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/>',
  moon: '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79Z"/>',
  chevronLeft: '<path d="m15 18-6-6 6-6"/>',
  chevronRight: '<path d="m9 18 6-6-6-6"/>',
  chevronDown: '<path d="m6 9 6 6 6-6"/>',
  chevronUp: '<path d="m18 15-6-6-6 6"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
  folder: '<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>',
  trash: '<path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M10 11v6M14 11v6"/>',
  rotateCw: '<path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/>',
  film: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M7 3v18M17 3v18M3 8h4M3 16h4M17 8h4M17 16h4"/>',
  upload: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5-5-5 5M12 3v12"/>',
  alert: '<path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z"/><path d="M12 9v4M12 17h.01"/>',
  checkBtn: '<rect x="3" y="3" width="18" height="18" rx="4"/><path d="m8.5 12.5 2.5 2.5 5-5.5"/>',
  wrench: '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
  play: '<path d="M7 4.5v15l12-7.5z" fill="currentColor" stroke="none"/>',
  pause: '<rect x="6" y="4.5" width="4" height="15" rx="1" fill="currentColor" stroke="none"/><rect x="14" y="4.5" width="4" height="15" rx="1" fill="currentColor" stroke="none"/>',
  scissors: '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4 8.12 15.88M14.47 14.48 20 20M8.12 8.12 12 12"/>',
  zoomIn: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3M11 8v6M8 11h6"/>',
  zoomOut: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3M8 11h6"/>',
  terminal: '<path d="m4 17 6-6-6-6M12 19h8"/>',
  copy: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
  resetCcw: '<path d="M3 12a9 9 0 1 0 9-9c-2.52 0-4.93 1-6.74 2.74L3 8"/><path d="M3 3v5h5"/>',
  skipBack: '<path d="M19 20 9 12l10-8z" fill="currentColor" stroke="none"/><path d="M5 4.5v15"/>',
  skipFwd: '<path d="M5 4l10 8-10 8z" fill="currentColor" stroke="none"/><path d="M19 4.5v15"/>',
  eye: '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/>',
  eyeOff: '<path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 10 8 10 8a18.5 18.5 0 0 1-2.16 3.19M6.61 6.61A13.5 13.5 0 0 0 2 12s3 8 10 8a9.74 9.74 0 0 0 5.39-1.61M14.12 14.12a3 3 0 1 1-4.24-4.24M2 2l20 20"/>',
  flag: '<path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><path d="M4 22v-7"/>',
  undo: '<path d="M3 7v6h6"/><path d="M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13"/>',
  redo: '<path d="M21 7v6h-6"/><path d="M3 17a9 9 0 0 1 9-9 9 9 0 0 1 6 2.3L21 13"/>',
  grip: '<circle cx="9" cy="5" r="1"/><circle cx="9" cy="12" r="1"/><circle cx="9" cy="19" r="1"/><circle cx="15" cy="5" r="1"/><circle cx="15" cy="12" r="1"/><circle cx="15" cy="19" r="1"/>',
  swap: '<path d="M16 3l4 4-4 4"/><path d="M20 7H4"/><path d="M8 21l-4-4 4-4"/><path d="M4 17h16"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/><path d="M12 15V3"/>',
  expand: '<path d="M8 3H5a2 2 0 0 0-2 2v3M21 8V5a2 2 0 0 0-2-2h-3M3 16v3a2 2 0 0 0 2 2h3M16 21h3a2 2 0 0 0 2-2v-3"/>',
  compress: '<path d="M8 3v3a2 2 0 0 1-2 2H3M21 8h-3a2 2 0 0 1-2-2V3M3 16h3a2 2 0 0 1 2 2v3M16 21v-3a2 2 0 0 1 2-2h3"/>',
};

function ic(name, size = 16) {
  return `<svg class="ic" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${ICONS[name] || ''}</svg>`;
}

const MARK_SVG = '<svg viewBox="0 0 16 16" width="16" height="16"><rect x="1" y="1" width="14" height="14" rx="4" fill="currentColor"/><path d="M6.3 5.1v5.8l4.7-2.9z" fill="var(--bg)"/></svg>';

// ---------- themes & layouts ----------

const THEMES = [
  { id: 'gold', ru: 'Gold · тёмное золото', en: 'Gold · dark gold', bg: '#12110e', accent: '#ffc24a', dark: true },
  { id: 'gold-light', ru: 'Gold Light · светлое золото', en: 'Gold Light · light gold', bg: '#fbf6e9', accent: '#9a6a0f', dark: false },
  { id: 'ember', ru: 'Ember · тёплый тёмный', en: 'Ember · warm dark', bg: '#161513', accent: '#e07a4f', dark: true },
  { id: 'paper', ru: 'Paper · тёплый светлый', en: 'Paper · warm light', bg: '#f7f4ee', accent: '#c2542b', dark: false },
  { id: 'midnight', ru: 'Midnight · ночной синий', en: 'Midnight · night blue', bg: '#0b0d14', accent: '#6ea8fe', dark: true },
  { id: 'daylight', ru: 'Daylight · дневной', en: 'Daylight · crisp light', bg: '#f5f7fa', accent: '#2563eb', dark: false },
  { id: 'nord', ru: 'Nord · северный', en: 'Nord · nordic slate', bg: '#1b2028', accent: '#88c0d0', dark: true },
  { id: 'frost', ru: 'Frost · морозный', en: 'Frost · cool light', bg: '#f3f5f7', accent: '#2b6cb0', dark: false },
  { id: 'moss', ru: 'Moss · мох', en: 'Moss · mossy dark', bg: '#12140f', accent: '#a3c96b', dark: true },
  { id: 'sage', ru: 'Sage · шалфей', en: 'Sage · sage light', bg: '#f2f4ee', accent: '#3f7d3a', dark: false },
  { id: 'plum', ru: 'Plum · слива', en: 'Plum · aubergine', bg: '#17131a', accent: '#d98fc7', dark: true },
  { id: 'blush', ru: 'Blush · румянец', en: 'Blush · rosy light', bg: '#faf4f2', accent: '#c2456b', dark: false },
];
const LAYOUTS = ['stack', 'console', 'film'];
const SCALES = [0.9, 1.0, 1.1, 1.25];
const LANGS = ['auto', 'ru', 'en', 'uk', 'de', 'fr', 'es', 'it', 'pt', 'pl', 'tr', 'kk', 'zh', 'ja', 'ko'];

// ---------- i18n ----------

const I18N = {
  ru: {
    'nav.videos': 'Видео', 'nav.editor': 'Редактор', 'nav.settings': 'Настройки',
    'tb.theme': 'Темы', 'tb.lang': 'Switch language', 'tb.min': 'Свернуть', 'tb.max': 'Развернуть', 'tb.restore': 'Восстановить', 'tb.close': 'Закрыть',
    'drop.title': 'Отпустите, чтобы добавить видео',
    'common.loading': 'Загрузка…', 'common.cancel': 'Отмена', 'common.yes': 'Да', 'common.save': 'Сохранить', 'common.retry': 'Повторить',
    'dd.search': 'Поиск…', 'dd.empty': 'Ничего не найдено',
    'videos.new': 'Новое видео', 'videos.emptyTitle': 'Видео пока нет', 'videos.emptyHint': 'Создайте видео и перетащите в окно файлы',
    'videos.files': 'файлов: {n}', 'videos.src': 'исходники {v}', 'videos.out': 'итог {v}', 'videos.remove': 'Убрать из истории',
    'new.title': 'Новое видео', 'new.name': 'Название', 'new.ph': 'Можно пустым: возьмём имя первого файла', 'new.create': 'Создать',
    'del.title': 'Убрать видео из истории?', 'del.text': 'Запись исчезнет из приложения. Исходники на диске и готовый файл останутся.', 'del.yes': 'Убрать',
    'status.draft': 'Черновик', 'status.analyzing': 'Анализ', 'status.review': 'Ревью сцен', 'status.rendering': 'Сборка', 'status.done': 'Итог готов', 'status.uploaded': 'Опубликовано', 'status.archived': 'Архив',
    'fstatus.pending': 'В очереди', 'fstatus.analyzing': 'Анализ', 'fstatus.configured': 'Готов к анализу', 'fstatus.ready': 'Готов', 'fstatus.error': 'Ошибка', 'fstatus.cancelled': 'Отменён',
    'stage.probe': 'Определение параметров', 'stage.audio': 'Извлечение звука', 'stage.transcribe': 'Распознавание речи', 'stage.vad': 'Поиск речи', 'stage.scenes': 'Нарезка на сцены', 'stage.rate': 'Оценка сцен',
    'stage.render': 'Рендер клипов', 'stage.concat': 'Склейка звука', 'stage.loudnorm': 'Нормализация громкости', 'stage.finalize': 'Финальная сборка', 'stage.select': 'Подбор сцен',
    'batch.back': 'Видео', 'batch.namePh': 'Название видео',
    'files.title': 'Файлы', 'files.add': 'Добавить файлы', 'files.empty': 'Перетащите видео в окно или нажмите «Добавить файлы»', 'files.rm': 'Убрать из видео',
    'files.reanalyze': 'Пересчитать анализ', 'files.mode3': '3 дорожки', 'files.modeN': '{n} дорожк.', 'files.mode1': '1 дорожка',
    'files.up': 'Выше', 'files.down': 'Ниже', 'files.drag': 'Изменить порядок', 'files.reverse': 'Наоборот', 'files.cancelled': 'Анализ отменён · можно запустить заново',
    'files.analyze': 'Начать анализ', 'files.track': 'Дорожка {n}', 'files.noVoice': 'Нет дорожки «Голос» · анализ и сборка недоступны', 'files.noAudio': 'В файле нет аудиодорожек',
    'role.voice': 'Голос', 'role.app': 'Звук', 'role.ignore': 'Игнор',
    'gains.empty': 'Добавьте файлы · появятся ползунки громкости дорожек',
    'tracks.confirmTitle': 'Перезапустить анализ файла?', 'tracks.confirmText': 'Файл уже проанализирован. Смена ролей дорожек сбросит сцены, оценки и кэш клипов и заново запустит анализ.',
    'set.title': 'Параметры сборки', 'set.saved': 'Сохранено', 'set.saving': 'Сохранение…',
    'set.target': 'Итоговый хронометраж', 'set.min': 'мин', 'set.srcRuntime': 'Исходный хронометраж', 'set.tmode.manual': 'Вручную', 'set.tmode.auto': 'Авто', 'set.autoInfo': 'Авто: {min} мин', 'set.autoThreshold': 'порог {v}',
    'sum.source': 'Исходники', 'sum.selected': 'Выбрано / цель', 'sum.clips': 'Клипов', 'sum.clipsSub': 'после склейки соседних', 'sum.preset': 'Качество', 'sum.videos': '{n} видео',
    'set.quality': 'Качество', 'set.qhint': '(итоговый размер / время рендера)', 'set.await': 'ожидаем расшифровки…', 'set.est': '~{size} · ~{time}', 'set.estFast': '<2 мин',
    'set.p.quality': 'Качество', 'set.p.balance': 'Баланс', 'set.p.size': 'Размер',
    'set.gains': 'Громкость дорожек', 'set.mic': 'Микрофон', 'set.discord': 'Дискорд', 'set.game': 'Игра', 'set.t1': 'Дорожка 1', 'set.t2': 'Дорожка 2', 'set.t3': 'Дорожка 3', 'set.db': 'дБ',
    'set.advanced': 'Дополнительно', 'set.fade': 'Фейд на стыках, с', 'set.pauseSplit': 'Пауза-разделитель, с', 'set.maxScene': 'Макс. сцена, с', 'set.minScene': 'Мин. сцена, с', 'set.padBefore': 'Запас до речи, с', 'set.padAfter': 'Запас после речи, с',
    'set.advHint': 'Смена параметров пересчитает сцены из кэша. Оценки сохранятся, ручные галочки сбросятся.',
    'sc.title': 'Сцены', 'sc.wait': 'Сцены появятся после анализа', 'sc.auto': 'Авто-отбор', 'sc.keepAll': 'Оставить всё', 'sc.clear': 'Снять всё', 'sc.rate': 'Оценить сцены', 'sc.rerate': 'Оценить заново', 'sc.rateUnscored': 'Оценить неоценённые',
    'sc.noKey': 'Ключ нейросети не задан: оценки недоступны', 'sc.noKeyHint': 'Укажите ключ в настройках и нажмите «Оценить сцены»',
    'sc.count': 'сцен: {n}', 'sc.selected': 'Выбрано', 'sc.of': 'из', 'sc.clips': 'клипов: {n}',
    'col.time': 'Время', 'col.dur': 'Длит.', 'col.score': 'Оценка', 'col.type': 'Тип', 'col.what': 'Что происходит',
    'act.render': 'Собрать итог', 'act.rebuild': 'Пересобрать итог', 'fab.clips': 'Клипов', 'fab.minutes': 'Хронометраж', 'fab.quality': 'Качество', 'fab.estimate': 'Размер и время', 'fab.rendering': 'Сборка…', 'act.hint': '{clips} клипов · {min} мин · {preset}', 'act.cancel': 'Отменить сборку', 'act.cancelAnalysis': 'Отменить анализ',
    'reason.rendering': 'Идёт сборка', 'reason.archived': 'Исходники удалены в архив', 'reason.selecting': 'Идёт подбор сцен', 'reason.noFiles': 'Сначала добавьте файлы', 'reason.analyzing': 'Идёт анализ файлов', 'reason.noReady': 'Нет готовых файлов', 'reason.noScenes': 'Не выбрано ни одной сцены',
    'reason.noAudio': 'В файле «{name}» не найдены аудиодорожки', 'reason.noVoice': 'В файле «{name}» не назначена дорожка «Голос»', 'reason.pendingConfigured': 'Есть файлы, ожидающие анализа · нажмите «Начать анализ»',
    'res.openFolder': 'Открыть папку', 'res.uploadedBtn': 'Отметить как опубликованное', 'res.uploadedAt': 'Опубликовано · {when}', 'res.link': 'ссылка', 'res.toEditor': 'Перейти в редактор',
    'res.copyChapters': 'Скопировать главы', 'res.saveChapters': 'Сохранить .txt',
    'res.stale': 'Сцены изменились после сборки, пересоберите итог', 'res.cleanup': 'Удалить исходники в корзину…',
    'res.sourcesN': '{n} файл(ов) · {size}', 'res.notUploaded': 'итог ещё не отмечен как опубликованный',
    'res.archived': 'Исходники удалены в корзину · освобождено {size}',
    'cl.title': 'Удалить исходники?', 'cl.warnDone': 'Итог ещё не отмечен как опубликованный. ', 'cl.text': 'Файлы переместятся в корзину Windows (можно восстановить). Временные файлы анализа удалятся.',
    'cl.clipsHelp': 'Клипы итога в кэше (≈{size}) нужны редактору: благодаря им final.mp4 можно пересобирать быстро и даже без исходников.',
    'cl.dropClips': 'Удалить и клипы кэша ({size})', 'cl.dropClipsHint': 'Освободит место, но редактор этого видео не сможет пересобирать итог',
    'cl.total': 'Всего: {size}', 'cl.leave': 'Оставить', 'cl.toBin': 'Удалить в корзину',
    'rebuild.title': 'Пересобрать итог?', 'rebuild.text': 'Старый final.mp4 будет заменён новым.',
    'ev.title': 'Журнал', 'ev.empty': 'Событий пока нет',
    'con.title': 'Консоль', 'con.empty': 'Пока пусто', 'con.errorsOnly': 'Только ошибки', 'con.copy': 'Скопировать', 'con.open': 'Открыть файл', 'con.loading': 'Загрузка…',
    'cache.title': 'Кэш сборки', 'cache.desc': 'Нарезанные клипы итогов, миниатюры, волновые формы и временные файлы. Клипы позволяют редактору пересобирать итог без исходников. Расшифровки и сцены не удаляются.',
    'cache.size': 'Занято: {size}', 'cache.clear': 'Очистить кэш', 'cache.clearTitle': 'Очистить кэш сборки?', 'cache.clearText': 'Будут удалены клипы итогов, миниатюры, волны и временные файлы. Редактор сможет пересобрать итог из исходников, если они ещё на месте.', 'cache.cleared': 'Кэш очищен', 'cache.empty': 'Кэш пуст',
    'toast.copied': 'Скопировано', 'toast.chaptersSaved': 'Главы сохранены: {path}', 'toast.skipped': 'Пропущено: {list}', 'toast.uploaded': 'Отмечено как опубликованное', 'toast.cleaned': 'Исходники перемещены в корзину', 'toast.rating': 'Оценка сцен запущена', 'toast.analysisStarted': 'Анализ запущен',
    'skip.notFound': 'файл не найден', 'skip.dupe': 'уже в видео', 'skip.badPath': 'некорректный путь', 'skip.probe': 'ошибка чтения файла', 'skip.noAudio': 'нет аудиодорожек',
    'notif.analysisDone': 'Анализ завершён: {name}', 'notif.analysisError': 'Ошибка анализа: {name}', 'notif.ratingDone': 'Оценка сцен завершена: {name}', 'notif.analysisCancelled': 'Анализ отменён: {name}',
    'notif.renderDone': 'Итог собран: {name} · {min} мин, {size}', 'notif.renderError': 'Ошибка сборки', 'notif.renderCancelled': 'Сборка отменена',
    'set2.title': 'Настройки', 'ds.title': 'Нейросеть: оценка сцен',
    'ds.provider': 'Провайдер', 'ds.baseUrl': 'Адрес API (base URL)', 'ds.key': 'API-ключ', 'ds.keySet': 'ключ сохранён; оставьте пустым, чтобы не менять', 'ds.keyEmpty': 'вставьте API-ключ', 'ds.keyOptional': 'не нужен для локального API', 'ds.enterBase': 'Укажите адрес API, чтобы загрузить модели',
    'ds.model': 'Модель', 'ds.refresh': 'Обновить список моделей', 'ds.loading': 'Загружаю модели…', 'ds.loaded': 'Моделей: {n}', 'ds.loadFail': 'Не удалось получить список: {msg}', 'ds.manualPh': 'впишите идентификатор модели вручную',
    'ds.test': 'Проверить подключение', 'ds.testing': 'Проверяю…', 'ds.ok': 'Подключение работает', 'ds.fail': 'Ошибка: {msg}',
    'ds.hint': 'Ключи хранятся в файле .env рядом с приложением и не попадают в git. Для локального API ключ обычно не нужен.', 'ds.needKey': 'Вставьте ключ и нажмите «Сохранить», список моделей подтянется автоматически',
    'sp.title': 'Распознавание речи', 'sp.model': 'Модель Whisper', 'sp.lang': 'Язык расшифровки', 'lang.auto': 'Авто (определять)', 'lang.ru': 'Русский', 'lang.en': 'English', 'lang.uk': 'Украинский', 'lang.de': 'Немецкий', 'lang.fr': 'Французский', 'lang.es': 'Испанский', 'lang.it': 'Итальянский', 'lang.pt': 'Португальский', 'lang.pl': 'Польский', 'lang.tr': 'Турецкий', 'lang.kk': 'Казахский', 'lang.zh': 'Китайский', 'lang.ja': 'Японский', 'lang.ko': 'Корейский', 'sp.hint': 'large-v3-turbo точнее и быстрее на RTX, medium запасная',
    'ui.title': 'Интерфейс', 'ui.theme': 'Тема', 'ui.layout': 'Вариант интерфейса', 'ui.scale': 'Масштаб интерфейса',
    'layout.stack': 'Стопка', 'layout.stack.desc': 'Панели одной колонкой, просто и предсказуемо',
    'layout.console': 'Пульт', 'layout.console.desc': 'Слева файлы, настройки и результат; справа сцены и кнопка сборки',
    'layout.film': 'Кинолента', 'layout.film.desc': 'Сверху сводка крупными цифрами, просторные сцены, сборка всегда под рукой',
    'beh.title': 'Поведение', 'beh.tray': 'Сворачивать в трей при закрытии', 'beh.trayDesc': 'Крестик прячет окно в трей; выйти можно из меню иконки', 'beh.notify': 'Уведомления', 'beh.notifyDesc': 'Анализ завершён, итог собран и другие события',
    'out.title': 'Папка вывода', 'out.label': 'Куда складывать готовые файлы', 'out.ph': 'по умолчанию: output рядом с приложением',
    'form.saved': 'Сохранено',
    'dev.title': 'Режим разработчика', 'dev.open': 'Открыть меню разработчика', 'dev.back': 'Настройки', 'dev.saved': 'Сохранено',
    'dev.prompt': 'Системный промпт оценки сцен', 'dev.promptDesc': 'Заголовок и описание сцен пишутся на языке речи сцены. Важно: уже полученные оценки хранятся в базе и сами не меняются. Чтобы применить промпт к разобранному видео, нажмите «Оценить заново» в списке сцен этого видео.', 'dev.promptReset': 'Сбросить на стандартный', 'dev.promptDefault': 'стандартный', 'dev.promptVer': 'встроенный v{v}', 'dev.promptCustom': 'свой',
    'dev.rating': 'Параметры оценки (LLM)', 'dev.temp': 'Температура', 'dev.maxTokens': 'Максимум токенов', 'dev.batchSize': 'Сцен в запросе',
    'dev.whisper': 'Распознавание речи', 'dev.language': 'Язык', 'dev.beam': 'Beam size', 'dev.parallel': 'Параллельных файлов', 'dev.vad': 'VAD-фильтр', 'dev.fallback': 'Запасная модель', 'dev.parallelNote': 'Параллельность применяется сразу после сохранения. Язык auto означает автоопределение.', 'dev.parallelWarn': 'Больше 3 файлов может не хватить видеопамяти (особенно на 8 ГБ). Если начнутся ошибки, снизьте значение.',
    'dev.presets': 'Пресеты качества', 'dev.cq': 'CQ', 'dev.mbps': 'Мбит/с (эталон 1080p60)', 'dev.speed': 'Скорость рендера (× реального времени)',
    'dev.render': 'Рендер', 'dev.nvenc': 'Пресет NVENC', 'dev.lookahead': 'Lookahead', 'dev.maxrate': 'Maxrate', 'dev.bufsize': 'Bufsize', 'dev.abr': 'Аудио, битрейт',
    'dev.smart': 'Умный отбор и нарезка', 'dev.smartHint': 'Параметры применяются к следующему анализу и оценке; авто-цель и обрезка вокруг цитаты пересчитывают отбор сразу.', 'dev.featEnabled': 'Аудио-фичи (смех, перекрытие голосов, громкость игры)', 'dev.featMotion': 'Учитывать движение кадров (медленно)', 'dev.featStrength': 'Сила бонуса фич', 'dev.rerank': 'Второй проход (переранжирование всех сцен)', 'dev.hookEnabled': 'Обрезка длинных сцен вокруг цитаты (hook)', 'dev.hookMinScene': 'Обрезать сцены длиннее, с', 'dev.hookWindow': 'Окно вокруг цитаты, с', 'dev.hookMinClip': 'Минимальная длина клипа, с', 'dev.autoTarget': 'Авто-хронометраж', 'dev.autoShare': 'Доля от материала', 'dev.autoMin': 'Минимум, мин', 'dev.autoMax': 'Максимум, мин', 'dev.autoThreshold': 'Порог оценки', 'dev.autoGap': 'Разрыв оценок для колена', 'dev.defaults': 'По умолчанию для новых видео', 'dev.target': 'Хронометраж', 'dev.scene': 'Сцены', 'dev.sound': 'Звук', 'dev.info': 'Системная информация',
    'dev.reset': 'Сбросить параметры разработчика', 'dev.resetTitle': 'Сбросить параметры разработчика?', 'dev.resetText': 'Все параметры меню разработчика (промпт, LLM, Whisper, пресеты, рендер, умный отбор, дефолты сцен и звука) вернутся к значениям по умолчанию. Тема, язык, ключи API и ваши видео не изменятся.', 'dev.resetDone': 'Параметры разработчика сброшены',
    'ed.title': 'Редактор', 'ed.pick': 'Видео', 'ed.toBatch': 'Открыть видео', 'ed.empty': 'Пока нет собранных итогов', 'ed.emptyHint': 'Соберите итог в разделе «Видео», затем вернитесь сюда, чтобы убрать лишние сцены и пересобрать.',
    'ed.clips': 'Сцены итога', 'ed.clipsSub': 'снятая галочка уберёт сцену из итога', 'ed.addTitle': 'Вне итога', 'ed.addHint': 'Сцены, которые не вошли в текущий итог. Отметьте, чтобы добавить при пересборке.',
    'ed.play': 'Воспроизвести (пробел)', 'ed.pause': 'Пауза (пробел)', 'ed.prev': 'Предыдущий разрез или сцена (←)', 'ed.next': 'Следующий разрез или сцена (→)',
    'ed.mode': 'Предпросмотр', 'ed.modeFinal': 'Итог', 'ed.modeDraft': 'Черновик',
    'ed.stat': 'В итоге: {clips} · {min} мин', 'ed.statBase': 'исходно: {clips} · {min} мин', 'ed.addedN': 'добавлено: {n}', 'ed.cutsN': 'разрезов: {n}',
    'ed.render': 'Пересобрать итог', 'ed.rendering': 'Пересборка…', 'ed.cancel': 'Отменить', 'ed.confirmTitle': 'Пересобрать итог?', 'ed.confirmText': 'Новый final.mp4 соберётся из выбранных кусков. Снятые сцены будут сняты и в списке сцен видео. Старую версию можно сохранить как final.prev.mp4 или перезаписать без неё.', 'ed.rebuildOverwrite': 'Перезаписать без prev', 'ed.rebuildKeep': 'Сохранить prev и пересобрать',
    'ed.reset': 'Сбросить к текущему итогу', 'ed.zoomIn': 'Приблизить', 'ed.zoomOut': 'Отдалить', 'ed.fit': 'Вписать', 'ed.cutBtn': 'Разрез (S)', 'ed.togglePart': 'Выкл/вкл кусок (Del)',
    'ed.hint': 'Пробел: пуск · S: разрез · Del: выкл/вкл кусок под плейхедом · ←/→: разрезы и сцены · J/L: скорость · M: флажок · Ctrl+~: во весь экран · Ctrl+Z / Ctrl+Shift+Z: отмена / повтор',
    'ed.speed': 'Скорость воспроизведения', 'ed.speedReset': 'Скорость (клик: сброс к 1x · J: медленнее · L: быстрее)', 'ed.speedSlower': 'Медленнее (J)', 'ed.speedFaster': 'Быстрее (L)',
    'ed.markBtn': 'Флажок', 'ed.markShort': 'Флажки', 'ed.markDefault': 'Флажок {n}', 'ed.markAddedToast': 'Флажок на {t} · клик по значку флажка для изменения',
    'ed.markLabel': 'Название флажка', 'ed.markColor': 'Цвет флажка', 'ed.markSave': 'Сохранить', 'ed.markDelete': 'Удалить', 'ed.markGo': 'Перейти',
    'ed.marksEmpty': 'Флажков пока нет. Нажмите M в нужном месте таймлайна.',
    'ed.undo': 'Отменить (Ctrl+Z)', 'ed.redo': 'Вернуть (Ctrl+Shift+Z)',
    'ed.addPosInfo': 'Место вставки при пересборке (сортировка по порядку файла и времени в источнике)', 'ed.cutTip': 'Разрез на {t}',
    'ed.parts': 'части', 'ed.partN': 'часть {n}', 'ed.busy': 'Пересборка сейчас недоступна: {reason}', 'ed.noScenesLeft': 'Не осталось ни одного куска итога',
    'ed.addNoSrc': 'исходник недоступен', 'ed.addedTag': 'будет добавлена', 'ed.noCacheWarn': 'Клипы итога удалены из кэша, а исходники в корзине: пересборка невозможна.',
    'ed.done': 'Итог пересобран · частей: {n}, {min} мин', 'ed.err': 'Ошибка пересборки: {msg}', 'ed.cancelled': 'Пересборка отменена', 'ed.prevNote': 'прошлая версия: final.prev.mp4',
    'ed.waveLoading': 'Построение волны…', 'ed.waveError': 'Волновую форму загрузить не удалось', 'ed.videoLoading': 'Загрузка видео…', 'ed.videoError': 'Видео загрузить не удалось', 'ed.cutDone': 'Разрез сделан', 'ed.prevs': 'final.prev.mp4', 'ed.plus': '+{n} сцен', 'ed.offN': 'снято: {n}',
    'tip.edFullscreen': 'Во весь экран (Ctrl+~)',
    'tip.edExitFullscreen': 'Выйти из полноэкранного режима (Esc)',
    'tut.title': 'Знакомство с Goldcut', 'tut.skip': 'Пропустить', 'tut.back': 'Назад', 'tut.next': 'Далее', 'tut.done': 'Готово', 'tut.step': '{n} из {total}', 'tut.openSettings': 'Открыть настройки',
    'tut.s1.title': 'Добро пожаловать в Goldcut', 'tut.s1.text': 'Goldcut собирает готовый ролик из записи игры: расшифровывает речь, оценивает сцены, нарезает лучшие моменты и складывает final.mp4.',
    'tut.s2.title': 'API-ключ для оценки сцен', 'tut.s2.text': 'Сцены оценивает языковая модель. Укажите API-ключ в настройках: он хранится локально в .env и отправляется только выбранному провайдеру.',
    'tut.s3.title': 'Создайте видео и добавьте файлы', 'tut.s3.text': 'Нажмите «Новое видео» на главной или просто перетащите записи в окно. Файлы можно менять местами.',
    'tut.s4.title': 'Анализ и сцены', 'tut.s4.text': 'Goldcut расшифрует речь, разделит запись на сцены и оценит их. В списке сцен снимите лишние и оставьте самое интересное.',
    'tut.s5.title': 'Сборка и редактор', 'tut.s5.text': 'Нажмите «Собрать итог», чтобы получить final.mp4. В редакторе можно вырезать лишние куски, добавить снятые сцены, поставить флажки и пересобрать итог.',
    'tut.s6.title': 'Публикация и безопасность', 'tut.s6.text': 'После сборки скопируйте главы для описания YouTube. Исходники удаляются только в корзину и только после подтверждения.',
    'tip.provider': 'От какого сервиса брать оценки сцен: DeepSeek, OpenAI, Anthropic, OpenRouter или свой OpenAI-совместимый.',
    'tip.baseUrl': 'Адрес API провайдера. Для стандартных провайдеров заполнен автоматически; для «Свой» укажите адрес целиком, обычно с /v1.',
    'tip.key': 'Для локального OpenAI-совместимого API ключ обычно не нужен. Если ключ задан, он хранится в .env рядом с приложением и отправляется выбранному провайдеру.',
    'tip.model': 'Модель, которая оценивает сцены. Список подтягивается от провайдера; можно вписать идентификатор вручную.',
    'tip.whisperModel': 'Модель распознавания речи. large-v3-turbo точнее и быстрее на видеокартах NVIDIA, medium запасная.',
    'tip.tlang': 'Язык, на котором распознавать речь. «Авто» определяет язык сам; вручную полезно, если речь с акцентом или смесь языков.',
    'tip.theme': 'Цветовая тема интерфейса. Быстро переключается кнопкой в заголовке окна.',
    'tip.scale': 'Масштаб всего интерфейса: 100% по умолчанию, можно увеличить или уменьшить.',
    'tip.layout': 'Раскладка страницы видео: Стопка, Пульт или Кинолента.',
    'tip.tray': 'При нажатии крестика окно прячется в системный трей; выйти можно через меню иконки.',
    'tip.notify': 'Показывать уведомления о завершении анализа, сборки и других событиях.',
    'tip.outdir': 'Папка, куда сохраняются готовые final.mp4. Пусто: папка output рядом с приложением.',
    'tip.cache': 'Удалить кэш сборки: нарезанные клипы, миниатюры, волны и временные файлы. Расшифровки и сцены не удаляются.',
    'tip.target': 'Сколько минут итогового видео должно получиться. Авто-отбор выберет лучшие сцены под этот хронометраж.',
    'tip.tmode': 'Вручную: вы задаёте минуты. Авто: приложение само подбирает хронометраж по оценкам сцен (разрыв оценок, порог или доля материала).',
    'tip.quality': 'Пресеты сжатия: Качество (самый большой файл), Баланс, Размер (самый лёгкий). Рядом примерный размер и время сборки для текущего выбора.',
    'tip.gains': 'Насколько громко звучит каждая дорожка в итоге. Голос громче, Звук тише на величину из настроек; ползунок Игнора отключён.',
    'tip.role': 'Что делает дорожка: Голос расшифровывается и идёт в итог, Звук только подмешивается тише голоса, Игнор не используется.',
    'tip.analyze': 'Запустить анализ файлов с выбранными ролями дорожек. Пока есть необработанные файлы, сборка итога недоступна.',
    'tip.fade': 'Плавное появление и затухание звука на границах каждого клипа, чтобы не было щелчков.',
    'tip.pauseSplit': 'Пауза в речи такой длины считается границей новой сцены.',
    'tip.maxScene': 'Сцены длиннее этого значения разрезаются на части.',
    'tip.minScene': 'Сцены короче этого значения склеиваются с соседними.',
    'tip.padBefore': 'Сколько секунд речи оставить до начала фразы.',
    'tip.padAfter': 'Сколько секунд речи оставить после конца фразы.',
    'tip.scAuto': 'Автоматически выбрать лучшие сцены под выбранный хронометраж. Ручные галочки сбросятся.',
    'tip.scAll': 'Отметить все сцены как выбранные.',
    'tip.scNone': 'Снять все галочки со сцен.',
    'tip.scRate': 'Попросить нейросеть заново оценить сцены файла.',
    'tip.scRateUnscored': 'Оценить только сцены без оценки. Уже оценённые сцены не изменятся.',
    'tip.reanalyze': 'Пересчитать анализ: границы сцен, признаки и оценки по новым настройкам, без повторного распознавания речи.',
    'tip.cancelAnalysis': 'Остановить анализ, распознавание речи или оценку сцен. Запустить снова можно кнопкой «Повторить».',
    'tip.cancelRender': 'Остановить сборку итога. Уже готовый final.mp4 не изменится.',
    'tip.fileUp': 'Передвинуть файл выше. Порядок файлов определяет порядок сцен в итоге.',
    'tip.fileDown': 'Передвинуть файл ниже. Порядок файлов определяет порядок сцен в итоге.',
    'tip.fileDrag': 'Перетащите, чтобы изменить порядок файлов. Порядок файлов определяет порядок сцен в итоге.',
    'tip.filesReverse': 'Развернуть весь список: первый файл станет последним, последний - первым.',
    'tip.openFolder': 'Открыть папку с готовым final.mp4 в проводнике.',
    'tip.scrollBottom': 'Прокрутить страницу вниз.',
    'tip.uploaded': 'Отметить итог как опубликованный: видео получит статус «Опубликовано».',
    'tip.cleanup': 'После публикации исходники можно переместить в корзину Windows, чтобы освободить место.',
    'tip.copyChapters': 'Скопировать главы с таймкодами для описания YouTube: первая начинается с 0:00, каждая не короче 10 секунд.',
    'tip.saveChapters': 'Сохранить файл chapters.txt рядом с final.mp4.',
    'tip.toEditor': 'Открыть итог в редакторе: убрать или разрезать сцены и пересобрать final.mp4.',
    'tip.events': 'Что происходило с этим видео: этапы анализа, сборки и оценки.',
    'tip.console': 'Технический лог приложения: ошибки, предупреждения и что происходит внутри.',
    'tip.prompt': 'Инструкция для нейросети, как оценивать сцены. Пусто: используется встроенный шаблон. Смена промпта сбрасывает кэш оценок.',
    'tip.temp': 'Температура ответов LLM: меньше значит стабильнее, больше значит разнообразнее.',
    'tip.maxTokens': 'Ограничение длины ответа модели. Если ответы обрезаются, увеличьте.',
    'tip.batchSize': 'Сколько сцен отправлять нейросети в одном запросе: больше дешевле и быстрее, но выше риск обрезанного ответа.',
    'tip.featEnabled': 'Бонусы к оценке по звуку: смех, перекрытие голосов (говорят одновременно), всплески громкости речи и громкие места игры.',
    'tip.featMotion': 'Анализировать, насколько быстро меняется картинка (движение кадров), и добавлять за это бонус. Работает медленно: кадры читаются по всему видео, включайте если готовы ждать дольше.',
    'tip.featStrength': 'Насколько сильно аудио-фичи сдвигают оценку нейросети. 0: не влияют, 2: умеренно, максимальный сдвиг ±1.5 балла.',
    'tip.rerank': 'Второй проход: нейросеть видит все сцены видео сразу и выравнивает оценки относительно друг друга.',
    'tip.hookEnabled': 'Нейросеть находит яркую цитату (hook) сцены; длинные сцены при сборке обрезаются окном вокруг неё.',
    'tip.hookMinScene': 'Сцены длиннее этого значения обрезаются вокруг цитаты. Более короткие остаются целиком.',
    'tip.hookWindow': 'Длина клипа вокруг цитаты при обрезке длинной сцены.',
    'tip.hookMinClip': 'Минимальная длина обрезанного клипа: короче не делаем.',
    'tip.autoShare': 'Какая доля всего материала остаётся в итоге, если не сработали разрыв оценок или порог.',
    'tip.autoMin': 'Минимальный хронометраж, который может выбрать авто-режим.',
    'tip.autoMax': 'Максимальный хронометраж, который может выбрать авто-режим.',
    'tip.autoThreshold': 'Минимальная оценка сцены: всё ниже неё не попадает в итог, если не сработал разрыв оценок.',
    'tip.autoGap': 'Минимальный разрыв между соседними оценками, который считается границей «хорошее / плохое».',
    'tip.parallel': 'Сколько файлов расшифровывать одновременно. Больше быстрее, но больше памяти видеокарты.',
    'tip.language': 'Язык расшифровки: auto определяет автоматически, или укажите код (ru, en...).',
    'tip.beam': 'Ширина поиска Whisper: больше точнее, но медленнее. 5 оптимально.',
    'tip.fallback': 'Модель, которая используется, если основная не запустилась (например, нет CUDA).',
    'tip.vad': 'Голосовой детектор: вырезает тишину перед распознаванием, ускоряет и уменьшает галлюцинации.',
    'tip.cq': 'Квантователь NVENC (CQ): меньше значит лучше качество и больше файл.',
    'tip.mbps': 'Ожидаемый битрейт видео в Мбит/с при 1080p60. Нужен для оценки размера итога; для другого разрешения и fps масштабируется автоматически.',
    'tip.speed': 'Скорость рендера для оценки времени сборки: во сколько раз быстрее реального времени кодируется клип.',
    'tip.nvenc': 'Пресет кодировщика NVIDIA NVENC: p1 быстрее, p7 качественнее.',
    'tip.lookahead': 'Сколько кадров кодировщик смотрит вперёд для повышения качества. Больше медленнее.',
    'tip.maxrate': 'Потолок битрейта видео (например 80M). Защищает от всплесков размера.',
    'tip.bufsize': 'Размер буфера для потолка битрейта. Обычно в два раза больше maxrate.',
    'tip.abr': 'Битрейт звука в итоговом файле (AAC, например 256k).',
    'tip.defTarget': 'Хронометраж по умолчанию для новых видео.',
    'tip.loudnorm': 'Целевая громкость итога в LUFS. -16 типично для публикации; ближе к -14 громче.',
    'tip.gameOffset': 'Насколько тише игровой дорожки относительно голосов (дБ). Больше значит игра тише.',
    'tip.resetDev': 'Сбросить все параметры этого меню к значениям по умолчанию. Видео, тема, язык и ключи не затрагиваются.',
    'tip.edPick': 'Выберите видео с собранным итогом. Редактировать можно любой.',
    'tip.edMode': 'Итог: проигрывать текущий final.mp4 как есть. Черновик: на лету пропускать снятые куски и разрезы.',
    'tip.edCut': 'Разрезать клип в позиции плейхеда (клавиша S). Места разрезов отмечены белыми вертикальными чертами; когда плейхед рядом с разрезом, черта подсвечивается.',
    'tip.edMark': 'Поставить цветной флажок на позиции плейхеда (клавиша M), как в Premiere. Клик по флажку на линейке: переименовать, сменить цвет, перейти или удалить. Метки сохраняются на этом компьютере.',
    'tip.edMarks': 'Список флажков с переходом к ним одним кликом.',
    'tip.edUndo': 'Отменить последнее изменение в редакторе (Ctrl+Z): снятие галочек, разрезы, добавление сцен.',
    'tip.edRedo': 'Повторить отменённое изменение (Ctrl+Shift+Z).',
    'tip.edReset': 'Вернуть все галочки, разрезы и добавленные сцены к текущему собранному итогу.',
    'tip.edRender': 'Пересобрать final.mp4 из выбранных кусков. Можно сохранить старый итог как final.prev.mp4 или перезаписать без него.',
    'tip.edAdd': 'Сцены, которые не вошли в текущий итог. Отметьте, чтобы добавить их при пересборке.',
  },
  en: {
    'nav.videos': 'Videos', 'nav.editor': 'Editor', 'nav.settings': 'Settings',
    'tb.theme': 'Themes', 'tb.lang': 'Сменить язык', 'tb.min': 'Minimize', 'tb.max': 'Maximize', 'tb.restore': 'Restore', 'tb.close': 'Close',
    'drop.title': 'Release to add videos',
    'common.loading': 'Loading…', 'common.cancel': 'Cancel', 'common.yes': 'Yes', 'common.save': 'Save', 'common.retry': 'Retry',
    'dd.search': 'Search…', 'dd.empty': 'Nothing found',
    'videos.new': 'New video', 'videos.emptyTitle': 'No videos yet', 'videos.emptyHint': 'Create a video and drop files into the window',
    'videos.files': 'files: {n}', 'videos.src': 'source {v}', 'videos.out': 'result {v}', 'videos.remove': 'Remove from history',
    'new.title': 'New video', 'new.name': 'Name', 'new.ph': 'Optional: will use the first file name', 'new.create': 'Create',
    'del.title': 'Remove video from history?', 'del.text': 'The entry disappears from the app. Source files and the result file stay on disk.', 'del.yes': 'Remove',
    'status.draft': 'Draft', 'status.analyzing': 'Analyzing', 'status.review': 'Review', 'status.rendering': 'Rendering', 'status.done': 'Done', 'status.uploaded': 'Published', 'status.archived': 'Archived',
    'fstatus.pending': 'Queued', 'fstatus.analyzing': 'Analyzing', 'fstatus.configured': 'Ready for analysis', 'fstatus.ready': 'Ready', 'fstatus.error': 'Error', 'fstatus.cancelled': 'Cancelled',
    'stage.probe': 'Reading media info', 'stage.audio': 'Extracting audio', 'stage.transcribe': 'Transcribing', 'stage.vad': 'Detecting speech', 'stage.scenes': 'Building scenes', 'stage.rate': 'Rating scenes',
    'stage.render': 'Rendering clips', 'stage.concat': 'Joining audio', 'stage.loudnorm': 'Normalizing loudness', 'stage.finalize': 'Final mux', 'stage.select': 'Selecting scenes',
    'batch.back': 'Videos', 'batch.namePh': 'Video name',
    'files.title': 'Files', 'files.add': 'Add files', 'files.empty': 'Drop videos into the window or click “Add files”', 'files.rm': 'Remove from video',
    'files.reanalyze': 'Re-run analysis', 'files.mode3': '3 tracks', 'files.modeN': '{n} tracks', 'files.mode1': '1 track',
    'files.up': 'Move up', 'files.down': 'Move down', 'files.drag': 'Reorder', 'files.reverse': 'Reverse', 'files.cancelled': 'Analysis cancelled · you can restart it',
    'files.analyze': 'Start analysis', 'files.track': 'Track {n}', 'files.noVoice': 'No “Voice” track · analysis and assembly are unavailable', 'files.noAudio': 'No audio tracks in this file',
    'role.voice': 'Voice', 'role.app': 'App', 'role.ignore': 'Ignore',
    'gains.empty': 'Add files · gain sliders for their tracks will appear',
    'tracks.confirmTitle': 'Restart file analysis?', 'tracks.confirmText': 'This file is already analyzed. Changing track roles will reset scenes, ratings and the clip cache and restart analysis.',
    'set.title': 'Assembly settings', 'set.saved': 'Saved', 'set.saving': 'Saving…',
    'set.target': 'Final runtime', 'set.min': 'min', 'set.srcRuntime': 'Source runtime', 'set.tmode.manual': 'Manual', 'set.tmode.auto': 'Auto', 'set.autoInfo': 'Auto: {min} min', 'set.autoThreshold': 'threshold {v}',
    'sum.source': 'Sources', 'sum.selected': 'Selected / target', 'sum.clips': 'Clips', 'sum.clipsSub': 'after merging adjacent', 'sum.preset': 'Quality', 'sum.videos': '{n} video(s)',
    'set.quality': 'Quality', 'set.qhint': '(output size / render time)', 'set.await': 'waiting for analysis…', 'set.est': '~{size} · ~{time}', 'set.estFast': '<2 min',
    'set.p.quality': 'Quality', 'set.p.balance': 'Balanced', 'set.p.size': 'Compact',
    'set.gains': 'Track levels', 'set.mic': 'Microphone', 'set.discord': 'Discord', 'set.game': 'Game', 'set.t1': 'Track 1', 'set.t2': 'Track 2', 'set.t3': 'Track 3', 'set.db': 'dB',
    'set.advanced': 'Advanced', 'set.fade': 'Edge fade, s', 'set.pauseSplit': 'Scene split pause, s', 'set.maxScene': 'Max scene, s', 'set.minScene': 'Min scene, s', 'set.padBefore': 'Pad before speech, s', 'set.padAfter': 'Pad after speech, s',
    'set.advHint': 'Changing these rebuilds scenes from cache. Ratings are kept, manual picks reset.',
    'sc.title': 'Scenes', 'sc.wait': 'Scenes appear after analysis', 'sc.auto': 'Auto-select', 'sc.keepAll': 'Keep all', 'sc.clear': 'Clear all', 'sc.rate': 'Rate scenes', 'sc.rerate': 'Re-rate', 'sc.rateUnscored': 'Rate unscored',
    'sc.noKey': 'Model API key is not set: ratings unavailable', 'sc.noKeyHint': 'Set the key in Settings, then click “Rate scenes”',
    'sc.count': 'scenes: {n}', 'sc.selected': 'Selected', 'sc.of': 'of', 'sc.clips': 'clips: {n}',
    'col.time': 'Time', 'col.dur': 'Length', 'col.score': 'Score', 'col.type': 'Type', 'col.what': 'Scene',
    'act.render': 'Assemble', 'act.rebuild': 'Rebuild', 'fab.clips': 'Clips', 'fab.minutes': 'Runtime', 'fab.quality': 'Quality', 'fab.estimate': 'Size and time', 'fab.rendering': 'Rendering…', 'act.hint': '{clips} clips · {min} min · {preset}', 'act.cancel': 'Cancel render', 'act.cancelAnalysis': 'Cancel analysis',
    'reason.rendering': 'Rendering in progress', 'reason.archived': 'Sources were moved to archive', 'reason.selecting': 'Selecting scenes in progress', 'reason.noFiles': 'Add files first', 'reason.analyzing': 'Analysis in progress', 'reason.noReady': 'No analyzed files', 'reason.noScenes': 'No scenes selected',
    'reason.noAudio': 'File “{name}” has no audio tracks', 'reason.noVoice': 'File “{name}” has no “Voice” track', 'reason.pendingConfigured': 'Some files are waiting for analysis · click “Start analysis”',
    'res.openFolder': 'Open folder', 'res.uploadedBtn': 'Mark as published', 'res.uploadedAt': 'Published · {when}', 'res.link': 'link', 'res.toEditor': 'Open in editor',
    'res.copyChapters': 'Copy chapters', 'res.saveChapters': 'Save .txt',
    'res.stale': 'Scenes changed since the last build, rebuild the result', 'res.cleanup': 'Delete sources to Recycle Bin…',
    'res.sourcesN': '{n} file(s) · {size}', 'res.notUploaded': 'not marked as published yet',
    'res.archived': 'Sources moved to Recycle Bin · {size} freed',
    'cl.title': 'Delete source files?', 'cl.warnDone': 'The result is not marked as published yet. ', 'cl.text': 'Files go to the Windows Recycle Bin (recoverable). Temporary analysis files are removed.',
    'cl.clipsHelp': 'Cached result clips (≈{size}) power the editor: they let you rebuild final.mp4 quickly, even without the sources.',
    'cl.dropClips': 'Also delete cached clips ({size})', 'cl.dropClipsHint': 'Frees space, but the editor will not be able to rebuild this video',
    'cl.total': 'Total: {size}', 'cl.leave': 'Cancel', 'cl.toBin': 'Move to Recycle Bin',
    'rebuild.title': 'Rebuild the result?', 'rebuild.text': 'The existing final.mp4 will be replaced.',
    'ev.title': 'Log', 'ev.empty': 'No events yet',
    'con.title': 'Console', 'con.empty': 'Empty so far', 'con.errorsOnly': 'Errors only', 'con.copy': 'Copy', 'con.open': 'Open file', 'con.loading': 'Loading…',
    'cache.title': 'Render cache', 'cache.desc': 'Cut result clips, thumbnails, waveforms and temporary files. Clips let the editor rebuild the result without source files. Transcripts and scenes are not deleted.',
    'cache.size': 'Used: {size}', 'cache.clear': 'Clear cache', 'cache.clearTitle': 'Clear the render cache?', 'cache.clearText': 'Result clips, thumbnails, waveforms and temporary files will be deleted. The editor can rebuild a result from sources if they are still there.', 'cache.cleared': 'Cache cleared', 'cache.empty': 'Cache is empty',
    'toast.copied': 'Copied', 'toast.chaptersSaved': 'Chapters saved: {path}', 'toast.skipped': 'Skipped: {list}', 'toast.uploaded': 'Marked as published', 'toast.cleaned': 'Sources moved to Recycle Bin', 'toast.rating': 'Rating started', 'toast.analysisStarted': 'Analysis started',
    'skip.notFound': 'file not found', 'skip.dupe': 'already in video', 'skip.badPath': 'invalid path', 'skip.probe': 'failed to read file', 'skip.noAudio': 'no audio tracks',
    'notif.analysisDone': 'Analysis done: {name}', 'notif.analysisError': 'Analysis failed: {name}', 'notif.ratingDone': 'Scene rating done: {name}', 'notif.analysisCancelled': 'Analysis cancelled: {name}',
    'notif.renderDone': 'Result ready: {name} · {min} min, {size}', 'notif.renderError': 'Render failed', 'notif.renderCancelled': 'Render cancelled',
    'set2.title': 'Settings', 'ds.title': 'AI: scene rating',
    'ds.provider': 'Provider', 'ds.baseUrl': 'API base URL', 'ds.key': 'API key', 'ds.keySet': 'key saved; leave empty to keep it', 'ds.keyEmpty': 'paste your API key', 'ds.keyOptional': 'not needed for a local API', 'ds.enterBase': 'Enter the API address to load models',
    'ds.model': 'Model', 'ds.refresh': 'Reload model list', 'ds.loading': 'Loading models…', 'ds.loaded': 'Models: {n}', 'ds.loadFail': 'Could not load models: {msg}', 'ds.manualPh': 'type the model id manually',
    'ds.test': 'Test connection', 'ds.testing': 'Testing…', 'ds.ok': 'Connection works', 'ds.fail': 'Error: {msg}',
    'ds.hint': 'Keys are stored in the .env file next to the app and excluded from git. A local API usually needs no key.', 'ds.needKey': 'Paste the key and click Save, the model list loads automatically',
    'sp.title': 'Speech recognition', 'sp.model': 'Whisper model', 'sp.lang': 'Transcription language', 'lang.auto': 'Auto (detect)', 'lang.ru': 'Russian', 'lang.en': 'English', 'lang.uk': 'Ukrainian', 'lang.de': 'German', 'lang.fr': 'French', 'lang.es': 'Spanish', 'lang.it': 'Italian', 'lang.pt': 'Portuguese', 'lang.pl': 'Polish', 'lang.tr': 'Turkish', 'lang.kk': 'Kazakh', 'lang.zh': 'Chinese', 'lang.ja': 'Japanese', 'lang.ko': 'Korean', 'sp.hint': 'large-v3-turbo is more accurate and faster on RTX, medium is the fallback',
    'ui.title': 'Interface', 'ui.theme': 'Theme', 'ui.layout': 'Layout variant', 'ui.scale': 'UI scale',
    'layout.stack': 'Stack', 'layout.stack.desc': 'Single column of panels, simple and predictable',
    'layout.console': 'Console', 'layout.console.desc': 'Files, settings and result on the left; scenes and assemble button on the right',
    'layout.film': 'Filmstrip', 'layout.film.desc': 'Big summary figures on top, airy scenes, assemble always at hand',
    'beh.title': 'Behaviour', 'beh.tray': 'Minimize to tray on close', 'beh.trayDesc': 'The close button hides the window into the tray; quit from the tray menu', 'beh.notify': 'Notifications', 'beh.notifyDesc': 'Analysis finished, result assembled and other events',
    'out.title': 'Output folder', 'out.label': 'Where finished files go', 'out.ph': 'default: output next to the app',
    'form.saved': 'Saved',
    'dev.title': 'Developer mode', 'dev.open': 'Open developer menu', 'dev.back': 'Settings', 'dev.saved': 'Saved',
    'dev.prompt': 'Scene rating system prompt', 'dev.promptDesc': 'Scene titles and summaries follow the speech language. Note: existing scores are stored in the database and do not change on their own. To apply the prompt to an analyzed video, click Rate again in its scene list.', 'dev.promptReset': 'Reset to default', 'dev.promptDefault': 'default', 'dev.promptVer': 'built-in v{v}', 'dev.promptCustom': 'custom',
    'dev.rating': 'Rating parameters (LLM)', 'dev.temp': 'Temperature', 'dev.maxTokens': 'Max tokens', 'dev.batchSize': 'Scenes per request',
    'dev.whisper': 'Speech recognition', 'dev.language': 'Language', 'dev.beam': 'Beam size', 'dev.parallel': 'Parallel files', 'dev.vad': 'VAD filter', 'dev.fallback': 'Fallback model', 'dev.parallelNote': 'Parallelism applies right after saving. Language auto means auto-detect.', 'dev.parallelWarn': 'More than 3 files may exceed GPU memory (especially on 8 GB). If errors appear, lower the value.',
    'dev.presets': 'Quality presets', 'dev.cq': 'CQ', 'dev.mbps': 'Mbps (1080p60 reference)', 'dev.speed': 'Render speed (× realtime)',
    'dev.render': 'Render', 'dev.nvenc': 'NVENC preset', 'dev.lookahead': 'Lookahead', 'dev.maxrate': 'Maxrate', 'dev.bufsize': 'Bufsize', 'dev.abr': 'Audio bitrate',
    'dev.smart': 'Smart selection and cutting', 'dev.smartHint': 'Applied on the next analysis/rating; auto runtime and hook trimming re-select immediately.', 'dev.featEnabled': 'Audio features (laughter, voice overlap, game loudness)', 'dev.featMotion': 'Use frame motion (slow)', 'dev.featStrength': 'Feature bonus strength', 'dev.rerank': 'Second pass (rerank all scenes)', 'dev.hookEnabled': 'Trim long scenes around the hook', 'dev.hookMinScene': 'Trim scenes longer than, s', 'dev.hookWindow': 'Window around the hook, s', 'dev.hookMinClip': 'Min clip length, s', 'dev.autoTarget': 'Auto runtime', 'dev.autoShare': 'Share of the material', 'dev.autoMin': 'Minimum, min', 'dev.autoMax': 'Maximum, min', 'dev.autoThreshold': 'Score threshold', 'dev.autoGap': 'Score gap for knee', 'dev.defaults': 'Defaults for new videos', 'dev.target': 'Runtime', 'dev.scene': 'Scenes', 'dev.sound': 'Sound', 'dev.info': 'System info',
    'dev.reset': 'Reset developer settings', 'dev.resetTitle': 'Reset developer settings?', 'dev.resetText': 'All developer menu parameters (prompt, LLM, Whisper, presets, render, smart selection, scene and sound defaults) return to defaults. Theme, language, API keys and your videos stay untouched.', 'dev.resetDone': 'Developer settings reset',
    'ed.title': 'Editor', 'ed.pick': 'Video', 'ed.toBatch': 'Open video', 'ed.empty': 'No finished results yet', 'ed.emptyHint': 'Assemble a result in Videos, then come back here to drop extra scenes and rebuild.',
    'ed.clips': 'Result scenes', 'ed.clipsSub': 'unchecking removes the scene from the result', 'ed.addTitle': 'Not in result', 'ed.addHint': 'Scenes that are not part of the current result. Check them to add on rebuild.',
    'ed.play': 'Play (space)', 'ed.pause': 'Pause (space)', 'ed.prev': 'Previous cut or scene (←)', 'ed.next': 'Next cut or scene (→)',
    'ed.mode': 'Preview', 'ed.modeFinal': 'Result', 'ed.modeDraft': 'Draft',
    'ed.stat': 'In result: {clips} · {min} min', 'ed.statBase': 'was: {clips} · {min} min', 'ed.addedN': 'added: {n}', 'ed.cutsN': 'cuts: {n}',
    'ed.render': 'Rebuild result', 'ed.rendering': 'Rebuilding…', 'ed.cancel': 'Cancel', 'ed.confirmTitle': 'Rebuild the result?', 'ed.confirmText': 'The new final.mp4 will be built from the selected pieces. Removed scenes are unchecked in the video scene list too. You can keep the current version as final.prev.mp4 or overwrite it without a previous copy.', 'ed.rebuildOverwrite': 'Overwrite without prev', 'ed.rebuildKeep': 'Keep prev and rebuild',
    'ed.reset': 'Reset to current result', 'ed.zoomIn': 'Zoom in', 'ed.zoomOut': 'Zoom out', 'ed.fit': 'Fit', 'ed.cutBtn': 'Cut (S)', 'ed.togglePart': 'Toggle piece (Del)',
    'ed.hint': 'Space: play · S: cut · Del: toggle piece under playhead · ←/→: cuts & scenes · J/L: speed · M: marker · Ctrl+~: fullscreen · Ctrl+Z / Ctrl+Shift+Z: undo / redo',
    'ed.speed': 'Playback speed', 'ed.speedReset': 'Speed (click: reset to 1x · J: slower · L: faster)', 'ed.speedSlower': 'Slower (J)', 'ed.speedFaster': 'Faster (L)',
    'ed.markBtn': 'Marker', 'ed.markShort': 'Markers', 'ed.markDefault': 'Marker {n}', 'ed.markAddedToast': 'Marker at {t} · click the flag pin to edit',
    'ed.markLabel': 'Marker name', 'ed.markColor': 'Marker color', 'ed.markSave': 'Save', 'ed.markDelete': 'Delete', 'ed.markGo': 'Go to',
    'ed.marksEmpty': 'No markers yet. Press M at a timeline position.',
    'ed.undo': 'Undo (Ctrl+Z)', 'ed.redo': 'Redo (Ctrl+Shift+Z)',
    'ed.addPosInfo': 'Insertion position on rebuild (ordered by file order and source time)', 'ed.cutTip': 'Cut at {t}',
    'ed.parts': 'parts', 'ed.partN': 'part {n}', 'ed.busy': 'Rebuild is unavailable now: {reason}', 'ed.noScenesLeft': 'No result pieces left',
    'ed.addNoSrc': 'source unavailable', 'ed.addedTag': 'will be added', 'ed.noCacheWarn': 'Result clips are gone from the cache and the sources are in the Recycle Bin: rebuild is not possible.',
    'ed.done': 'Result rebuilt · parts: {n}, {min} min', 'ed.err': 'Rebuild failed: {msg}', 'ed.cancelled': 'Rebuild cancelled', 'ed.prevNote': 'previous version: final.prev.mp4',
    'ed.waveLoading': 'Building waveform…', 'ed.waveError': 'Could not load waveform', 'ed.videoLoading': 'Loading video…', 'ed.videoError': 'Could not load video', 'ed.cutDone': 'Cut added', 'ed.prevs': 'final.prev.mp4', 'ed.plus': '+{n} scenes', 'ed.offN': 'removed: {n}',
    'tip.edFullscreen': 'Fullscreen (Ctrl+~)',
    'tip.edExitFullscreen': 'Exit fullscreen (Esc)',
    'tut.title': 'Getting started with Goldcut', 'tut.skip': 'Skip', 'tut.back': 'Back', 'tut.next': 'Next', 'tut.done': 'Done', 'tut.step': '{n} of {total}', 'tut.openSettings': 'Open settings',
    'tut.s1.title': 'Welcome to Goldcut', 'tut.s1.text': 'Goldcut turns a gaming recording into a finished video: it transcribes speech, rates scenes, cuts the best moments and assembles final.mp4.',
    'tut.s2.title': 'API key for scene rating', 'tut.s2.text': 'Scenes are rated by an LLM. Add an API key in Settings: it is stored locally in .env and sent only to the chosen provider.',
    'tut.s3.title': 'Create a video and add files', 'tut.s3.text': 'Click New video on the main page or just drop recordings into the window. Files can be reordered.',
    'tut.s4.title': 'Analysis and scenes', 'tut.s4.text': 'Goldcut transcribes speech, splits the recording into scenes and rates them. Uncheck extra scenes and keep the best ones.',
    'tut.s5.title': 'Rendering and editor', 'tut.s5.text': 'Click Assemble to get final.mp4. In the editor you can cut extra pieces, add removed scenes, place markers and rebuild the result.',
    'tut.s6.title': 'Publishing and safety', 'tut.s6.text': 'After rendering, copy chapters for the YouTube description. Source files are removed only to the Recycle Bin and only after confirmation.',
    'tip.provider': 'Which service rates the scenes: DeepSeek, OpenAI, Anthropic, OpenRouter or a custom OpenAI-compatible one.',
    'tip.baseUrl': 'Provider API address. Pre-filled for standard providers; for Custom enter the full URL, usually with /v1.',
    'tip.key': 'A local OpenAI-compatible API usually needs no key. If set, the key is stored in .env next to the app and sent only to the selected provider.',
    'tip.model': 'Model that rates the scenes. The list is loaded from the provider; you can also type an id manually.',
    'tip.whisperModel': 'Speech recognition model. large-v3-turbo is more accurate and faster on NVIDIA GPUs, medium is the fallback.',
    'tip.tlang': 'Language to transcribe in. Auto detects it; manual helps with accents or mixed languages.',
    'tip.theme': 'Interface color theme. Also switchable from the title bar button.',
    'tip.scale': 'Scale of the whole interface: 100% by default, can be increased or decreased.',
    'tip.layout': 'Video page layout: Stack, Console or Filmstrip.',
    'tip.tray': 'The close button hides the window into the system tray; quit from the tray icon menu.',
    'tip.notify': 'Show notifications about finished analysis, renders and other events.',
    'tip.outdir': 'Folder where finished final.mp4 files go. Empty: the output folder next to the app.',
    'tip.cache': 'Delete the render cache: cut clips, thumbnails, waveforms and temporary files. Transcripts and scenes stay.',
    'tip.target': 'How many minutes the final video should have. Auto-select picks the best scenes for this runtime.',
    'tip.tmode': 'Manual: you set the minutes. Auto: the app picks the runtime from scene scores (score gap, threshold or share of the material).',
    'tip.quality': 'Compression presets: Quality (biggest file), Balanced, Compact (smallest). Shows the estimated size and render time for the current pick.',
    'tip.gains': 'How loud each track is in the final video. The game or app track is quieter by default; Ignore track sliders are disabled.',
    'tip.role': 'What the track is used for: Voice is transcribed and included in the result, App is only mixed in quieter than voices, Ignore is not used.',
    'tip.analyze': 'Start analyzing files with the selected track roles. Assembly stays unavailable while there are unanalyzed files.',
    'tip.fade': 'Fade in and out on every clip edge to avoid clicks.',
    'tip.pauseSplit': 'A speech pause of this length splits scenes.',
    'tip.maxScene': 'Scenes longer than this are split into parts.',
    'tip.minScene': 'Scenes shorter than this are merged with neighbours.',
    'tip.padBefore': 'Seconds of speech to keep before the phrase starts.',
    'tip.padAfter': 'Seconds of speech to keep after the phrase ends.',
    'tip.scAuto': 'Automatically pick the best scenes for the target runtime. Manual checkmarks reset.',
    'tip.scAll': 'Check all scenes.',
    'tip.scNone': 'Uncheck all scenes.',
    'tip.scRate': 'Ask the model to rate the file scenes again.',
    'tip.scRateUnscored': 'Rate only scenes without a score. Existing ratings stay unchanged.',
    'tip.reanalyze': 'Re-run analysis: scene boundaries, features and scores with current settings, without transcribing again.',
    'tip.cancelAnalysis': 'Stop analysis, speech recognition or scene rating. Restart later with Retry.',
    'tip.cancelRender': 'Stop assembling the result. The existing final.mp4 stays intact.',
    'tip.fileUp': 'Move the file up. File order determines the scene order in the result.',
    'tip.fileDown': 'Move the file down. File order determines the scene order in the result.',
    'tip.fileDrag': 'Drag to reorder files. File order determines the scene order in the result.',
    'tip.filesReverse': 'Reverse the whole list: the first file becomes last, and the last becomes first.',
    'tip.openFolder': 'Open the folder with the finished final.mp4 in Explorer.',
    'tip.scrollBottom': 'Scroll the page to the bottom.',
    'tip.uploaded': 'Mark the result as published: the video gets the Published status.',
    'tip.cleanup': 'After publishing, sources can be moved to the Windows Recycle Bin to free space.',
    'tip.copyChapters': 'Copy chapters with timecodes for the YouTube description: the first starts at 0:00, each lasts at least 10 seconds.',
    'tip.saveChapters': 'Save chapters.txt next to final.mp4.',
    'tip.toEditor': 'Open the result in the editor: remove or cut scenes and rebuild final.mp4.',
    'tip.events': 'What happened to this video: analysis, render and rating stages.',
    'tip.console': 'Technical app log: errors, warnings and what is going on inside.',
    'tip.prompt': 'Instructions for the model on how to rate scenes. Empty: the built-in template is used. Changing the prompt resets the rating cache.',
    'tip.temp': 'LLM temperature: lower is steadier, higher is more varied.',
    'tip.maxTokens': 'Limit on the model response length. Increase it if answers get truncated.',
    'tip.batchSize': 'How many scenes go to the model in one request: more is cheaper and faster but risks truncated answers.',
    'tip.featEnabled': 'Score bonuses from audio: laughter, voice overlap (talking at once), loud voice spikes and loud game moments.',
    'tip.featMotion': 'Analyze how fast the picture changes (frame motion) and add a bonus for it. Slow: frames are read across the whole video, enable only if you can wait longer.',
    'tip.featStrength': 'How much audio features shift the LLM score. 0: no effect, 2: moderate, max shift ±1.5 points.',
    'tip.rerank': 'Second pass: the model sees all scenes of the video at once and calibrates scores against each other.',
    'tip.hookEnabled': 'The model finds a bright quote (hook) of a scene; long scenes are trimmed around it on assembly.',
    'tip.hookMinScene': 'Scenes longer than this are trimmed around the hook. Shorter ones stay whole.',
    'tip.hookWindow': 'Clip length around the hook when trimming a long scene.',
    'tip.hookMinClip': 'Minimum trimmed clip length: never shorter.',
    'tip.autoShare': 'Share of all material kept in the result if neither the score gap nor the threshold worked.',
    'tip.autoMin': 'Minimum runtime the auto mode may pick.',
    'tip.autoMax': 'Maximum runtime the auto mode may pick.',
    'tip.autoThreshold': 'Minimum scene score: everything below is left out if the score gap did not work.',
    'tip.autoGap': 'Minimum gap between neighbouring scores treated as the good/bad boundary.',
    'tip.parallel': 'How many files are transcribed at once. More is faster but uses more GPU memory.',
    'tip.language': 'Transcription language: auto detects it, or set a code (ru, en...).',
    'tip.beam': 'Whisper search width: higher is more accurate but slower. 5 is optimal.',
    'tip.fallback': 'Model used when the main one cannot start (for example, no CUDA).',
    'tip.vad': 'Voice activity detector: cuts silence before recognition, speeds it up and reduces hallucinations.',
    'tip.cq': 'NVENC quantizer (CQ): lower means better quality and a bigger file.',
    'tip.mbps': 'Expected video bitrate in Mbps at 1080p60. Used for the size estimate; scales automatically for other resolutions and fps.',
    'tip.speed': 'Render speed used for the time estimate: how many times faster than real time a clip is encoded.',
    'tip.nvenc': 'NVIDIA NVENC encoder preset: p1 faster, p7 better quality.',
    'tip.lookahead': 'How many frames the encoder looks ahead to improve quality. More is slower.',
    'tip.maxrate': 'Video bitrate ceiling (e.g. 80M). Protects from size spikes.',
    'tip.bufsize': 'Rate control buffer for the bitrate ceiling. Usually twice maxrate.',
    'tip.abr': 'Audio bitrate in the final file (AAC, e.g. 256k).',
    'tip.defTarget': 'Default runtime for new videos.',
    'tip.loudnorm': 'Target loudness of the result in LUFS. -16 is typical for publishing; closer to -14 is louder.',
    'tip.gameOffset': 'How much quieter the game track is compared to voices (dB). More means quieter game.',
    'tip.resetDev': 'Reset all settings of this menu to defaults. Videos, theme, language and keys stay untouched.',
    'tip.edPick': 'Pick a video with an assembled result. Any of them can be edited.',
    'tip.edMode': 'Result: play the current final.mp4 as is. Draft: skip removed pieces and cuts on the fly.',
    'tip.edCut': 'Split the clip at the playhead (key S). Cut positions are shown as bright vertical lines; when the playhead is near a cut, it lights up.',
    'tip.edMark': 'Add a colored marker flag at the playhead (key M), like in Premiere. Click a flag pin on the ruler to rename, recolor, jump to or delete it. Markers are stored on this PC.',
    'tip.edMarks': 'List of markers to jump to with one click.',
    'tip.edUndo': 'Undo the last editor change (Ctrl+Z): checkbox toggles, cuts, added scenes.',
    'tip.edRedo': 'Redo an undone change (Ctrl+Shift+Z).',
    'tip.edReset': 'Restore all checkmarks, cuts and added scenes to the current assembled result.',
    'tip.edRender': 'Rebuild final.mp4 from the selected pieces. You can keep the old result as final.prev.mp4 or overwrite it without a previous copy.',
    'tip.edAdd': 'Scenes that are not part of the current result. Check them to add on rebuild.',
  },
};

let LANG = 'ru';
let APP = null;

function t(key, vars) {
  let s = (I18N[LANG] && I18N[LANG][key]) ?? I18N.ru[key] ?? key;
  if (vars) for (const k in vars) s = s.replace('{' + k + '}', vars[k]);
  return s;
}

const TYPE_ALIAS = { 'смешно': 'funny', 'funny': 'funny', 'экшен': 'action', 'action': 'action', 'общение': 'chatter', 'chatter': 'chatter', 'сюжет': 'story', 'story': 'story', 'бытовуха': 'routine', 'routine': 'routine', 'техника': 'tech', 'tech': 'tech', 'неясно': 'unclear', 'unclear': 'unclear' };
const TYPE_RU = { funny: 'смешно', action: 'экшен', chatter: 'общение', story: 'сюжет', routine: 'бытовуха', tech: 'техника', unclear: 'неясно' };
const TYPE_EN = { funny: 'funny', action: 'action', chatter: 'chatter', story: 'story', routine: 'routine', tech: 'tech', unclear: 'unclear' };
const TYPE_CLASS = { funny: 't-funny', action: 't-action', chatter: 't-chat', story: 't-story', routine: 't-routine', tech: 't-tech', unclear: 't-unclear' };
function canonType(v) { return TYPE_ALIAS[String(v || '').toLowerCase().trim()] || 'unclear'; }
function displayType(v) {
  if (!v) return '';
  const c = canonType(v);
  return LANG === 'en' ? TYPE_EN[c] : TYPE_RU[c];
}
const PRESETS = ['quality', 'balance', 'size'];
const BATCH_STATUS = { draft: 'muted', analyzing: 'blue', review: 'amber', rendering: 'blue', done: 'green', uploaded: 'green', archived: 'muted' };
const FILE_STATUS = { configured: 'amber', pending: 'muted', analyzing: 'blue', ready: 'green', error: 'red', cancelled: 'muted' };

// ---------- format ----------

function fmtDur(sec) {
  if (sec == null || isNaN(sec)) return '-';
  sec = Math.max(0, Math.round(sec));
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}` : `${m}:${String(s).padStart(2, '0')}`;
}
function fmtMin(sec) { return (Math.round((sec / 60) * 10) / 10).toString(); }
function fmtSize(b) {
  if (b == null) return '0 Б';
  const u = LANG === 'en' ? ['B', 'KB', 'MB', 'GB'] : ['Б', 'КБ', 'МБ', 'ГБ'];
  let i = 0, x = Number(b);
  while (x >= 1024 && i < u.length - 1) { x /= 1024; i++; }
  return x.toFixed(i ? 1 : 0) + ' ' + u[i];
}
function fmtTime(ts) {
  if (!ts) return '';
  const d = new Date(ts * 1000);
  return d.toLocaleString(LANG === 'en' ? 'en-GB' : 'ru-RU', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
}
function fmtClock(ts) {
  if (!ts) return '';
  const d = new Date(ts * 1000);
  return d.toLocaleTimeString(LANG === 'en' ? 'en-GB' : 'ru-RU', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}
function fmtDb(v) { return (v > 0 ? '+' : '') + Number(v).toFixed(0) + ' ' + t('set.db'); }
function setText(sel, val) { const el = $(sel); if (el && el.textContent !== val) el.textContent = val; }

// ---------- toast (queue) ----------

let toastQueue = [];
let toastBusy = false;
let toastTimer = null;
function toast(msg, kind = 'info') {
  toastQueue.push([msg, kind]);
  if (!toastBusy) nextToast();
}
function nextToast() {
  const el = $('#toast');
  if (!el) return;
  if (!toastQueue.length) {
    toastBusy = false;
    el.classList.add('hidden');
    return;
  }
  toastBusy = true;
  const [msg, kind] = toastQueue.shift();
  el.textContent = msg;
  el.className = 'toast' + (kind && kind !== 'info' ? ' ' + kind : '');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    el.classList.add('hidden');
    setTimeout(nextToast, 200);
  }, 3000);
}

// ---------- modal ----------

function openModal(title, html, onMount) {
  const root = $('#modal-root');
  root.innerHTML = `<div class="modal-backdrop"><div class="modal"><div class="modal-title">${esc(title)}</div>${html}</div></div>`;
  const close = () => { root.innerHTML = ''; document.removeEventListener('keydown', onKey); };
  const onKey = (e) => { if (e.key === 'Escape') close(); };
  document.addEventListener('keydown', onKey);
  root.querySelector('.modal-backdrop').onclick = (e) => {
    if (e.target.classList.contains('modal-backdrop') || e.target.closest('[data-close]')) close();
  };
  if (onMount) onMount(root.querySelector('.modal'), close);
}

function confirmModal(title, text) {
  return new Promise((resolve) => {
    openModal(title, `<div class="m-text">${esc(text)}</div>
      <div class="modal-actions"><button class="btn" data-close>${t('common.cancel')}</button><button class="btn primary" id="cf-yes">${t('common.yes')}</button></div>`,
      (modal, close) => {
        let done = false;
        const finish = (v) => { if (!done) { done = true; resolve(v); } };
        modal.querySelector('#cf-yes').onclick = () => { close(); finish(true); };
        modal.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', () => finish(false)));
        modal.parentElement.addEventListener('click', (e) => { if (e.target.classList.contains('modal-backdrop')) finish(false); });
      });
  });
}

// ---------- first-run tutorial ----------

const TUT = { idx: 0, open: false, keyHandler: null, highlightKey: false };
const TUT_STEPS = 6;

function tutStepHtml(n) {
  const icon = n === 1 ? 'film' : n === 2 ? 'wrench' : n === 3 ? 'plus' : n === 4 ? 'eye' : n === 5 ? 'scissors' : 'checkBtn';
  const action = n === 2 ? `<div class="tut-action"><button type="button" class="btn sm" id="tut-open-settings">${ic('wrench', 14)}${t('tut.openSettings')}</button></div>` : '';
  return `<div class="tut-body">
      <div class="tut-illus">${ic(icon, 24)}</div>
      <div class="tut-step-title">${t('tut.s' + n + '.title')}</div>
      <div class="tut-step-text">${t('tut.s' + n + '.text')}</div>
      ${action}
    </div>`;
}

function tutMount() {
  const total = TUT_STEPS;
  const n = TUT.idx + 1;
  const dots = Array.from({ length: total }, (_, i) => `<button type="button" class="tut-dot${i === TUT.idx ? ' active' : ''}${i < TUT.idx ? ' done' : ''}" data-tstep="${i}" aria-label="${esc(t('tut.step', { n: i + 1, total }))}"></button>`).join('');
  $('#modal-root').innerHTML = `<div class="modal-backdrop tut-backdrop"><div class="modal tut-modal" role="dialog" aria-modal="true" aria-label="${esc(t('tut.title'))}">
    <div class="tut-top"><span class="tut-brand">${ic('film', 15)}Goldcut</span><span class="tut-count">${esc(t('tut.step', { n, total }))}</span></div>
    <div class="tut-dots">${dots}</div>
    ${tutStepHtml(n)}
    <div class="tut-foot">
      <button type="button" class="btn ghost sm" id="tut-skip">${t('tut.skip')}</button>
      <span class="flex1"></span>
      <button type="button" class="btn sm" id="tut-back"${TUT.idx === 0 ? ' disabled' : ''}>${ic('chevronLeft', 14)}${t('tut.back')}</button>
      <button type="button" class="btn primary sm" id="tut-next">${TUT.idx >= total - 1 ? t('tut.done') : t('tut.next') + ic('chevronRight', 14)}</button>
    </div>
  </div></div>`;
  $('#tut-skip').onclick = () => tutClose(false);
  $('#tut-back').onclick = () => tutGo(TUT.idx - 1);
  $('#tut-next').onclick = () => tutGo(TUT.idx + 1);
  const openBtn = $('#tut-open-settings');
  if (openBtn) openBtn.onclick = () => tutClose(true);
  $$('.tut-dot', $('#modal-root')).forEach((d) => { d.onclick = () => tutGo(parseInt(d.dataset.tstep, 10)); });
}

function tutGo(i) {
  if (!TUT.open) return;
  if (i > TUT_STEPS - 1) { tutClose(false); return; }
  TUT.idx = Math.max(0, Math.min(TUT_STEPS - 1, i));
  tutMount();
}

function tutMarkDone() {
  if (APP) APP.tutorial_done = true;
  api('PUT', '/api/settings', { tutorial_done: true }).catch(() => {});
}

function tutClose(toSettings) {
  if (TUT.keyHandler) { document.removeEventListener('keydown', TUT.keyHandler); TUT.keyHandler = null; }
  TUT.open = false;
  $('#modal-root').innerHTML = '';
  tutMarkDone();
  if (toSettings) {
    TUT.highlightKey = true;
    if (route.name === 'settings') tutApplyKeyHighlight();
    else location.hash = '#/settings';
  }
}

function tutApplyKeyHighlight() {
  if (!TUT.highlightKey) return;
  TUT.highlightKey = false;
  setTimeout(() => {
    const el = $('#s-key');
    if (!el) return;
    const field = el.closest('.field') || el;
    field.classList.add('tut-highlight');
    try { el.scrollIntoView({ block: 'center', behavior: 'smooth' }); } catch (e) { try { el.scrollIntoView(); } catch (e2) { /* ignore */ } }
    try { el.focus({ preventScroll: true }); } catch (e) { try { el.focus(); } catch (e2) { /* ignore */ } }
    setTimeout(() => field.classList.remove('tut-highlight'), 3600);
  }, 60);
}

function openTutorial() {
  if (TUT.open) return;
  hideTip();
  TUT.open = true;
  TUT.idx = 0;
  TUT.keyHandler = (e) => {
    if (!TUT.open) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); tutGo(TUT.idx + 1); }
    else if (e.key === 'ArrowLeft') { e.preventDefault(); tutGo(TUT.idx - 1); }
    else if (e.key === 'Escape') { e.preventDefault(); tutClose(false); }
  };
  document.addEventListener('keydown', TUT.keyHandler);
  tutMount();
}

// ---------- float menu (custom dropdown) ----------

let _tip = null;
let _gtip = null, _gtimer = null, _gtarget = null;
function hideGTip() {
  clearTimeout(_gtimer); _gtimer = null; _gtarget = null;
  if (_gtip) { _gtip.remove(); _gtip = null; }
}
function hideTip() {
  if (_tip) { _tip.remove(); _tip = null; }
  hideGTip();
}
function showGTip(el) {
  const text = el.dataset.tip;
  if (!text || !document.body.contains(el)) return;
  hideTip();
  _gtarget = el;
  const tip = document.createElement('div');
  tip.className = 'scene-tip g-tip';
  const head = el.dataset.tipHead || '';
  tip.innerHTML = (head ? `<div class="st-title">${esc(head)}</div>` : '') + `<div class="st-text">${esc(text)}</div>`;
  document.body.appendChild(tip);
  const r = el.getBoundingClientRect();
  const tw = tip.offsetWidth, th = tip.offsetHeight;
  let left = Math.max(8, Math.min(r.left, window.innerWidth - tw - 8));
  let top = r.bottom + 7;
  if (top + th > window.innerHeight - 8) top = Math.max(8, r.top - th - 7);
  if (left + tw > window.innerWidth - 8) left = window.innerWidth - tw - 8;
  tip.style.left = left + 'px';
  tip.style.top = top + 'px';
  _gtip = tip;
}
document.addEventListener('mouseover', (e) => {
  const el = e.target && e.target.closest ? e.target.closest('[data-tip]') : null;
  if (el === _gtarget) return;
  hideGTip();
  if (!el) return;
  _gtimer = setTimeout(() => { _gtimer = null; showGTip(el); }, 380);
});
document.addEventListener('mouseout', (e) => {
  if (!_gtarget && !_gtimer) return;
  const el = e.target && e.target.closest ? e.target.closest('[data-tip]') : null;
  if (!el) return;
  const to = e.relatedTarget;
  if (to && el.contains(to)) return;
  hideGTip();
});
document.addEventListener('mousedown', () => hideGTip(), true);
function showTip(td) {
  hideTip();
  const title = td.dataset.tipTitle || '';
  const text = td.dataset.tipText || '';
  const meta = td.dataset.tipMeta || '';
  const hook = td.dataset.tipHook || '';
  if (!title && !text && !hook) return;
  const el = document.createElement('div');
  el.className = 'scene-tip';
  el.innerHTML = `<div class="st-title">${esc(title)}</div>${text ? `<div class="st-text">${esc(text)}</div>` : ''}${hook ? `<div class="st-hook">«${esc(hook)}»</div>` : ''}${meta ? `<div class="st-meta">${esc(meta)}</div>` : ''}`;
  document.body.appendChild(el);
  const r = td.getBoundingClientRect();
  const mw = el.offsetWidth, mh = el.offsetHeight;
  let left = r.left + 24;
  let top = r.bottom + 6;
  if (top + mh > window.innerHeight - 8) top = Math.max(8, r.top - mh - 6);
  left = Math.max(8, Math.min(left, window.innerWidth - mw - 8));
  el.style.left = left + 'px';
  el.style.top = top + 'px';
  _tip = el;
}

let _fm = null;
function closeFloatMenu() {
  if (!_fm) return;
  try { _fm.el.remove(); _fm.anchor.classList.remove('open'); } catch (e) { /* ignore */ }
  document.removeEventListener('mousedown', _fm.onDoc, true);
  window.removeEventListener('resize', closeFloatMenu);
  window.removeEventListener('scroll', _fm.onScroll, true);
  _fm = null;
}

function fmValueHtml(it) {
  const sw = it.swatch ? `<span class="theme-swatch" style="background:${it.swatch.bg}"><i style="background:${it.swatch.accent}"></i></span>` : (it.icon || '');
  const hint = it.hint ? `<span class="fm-hint">${esc(it.hint)}</span>` : '';
  return `${sw}<span class="fm-label">${esc(it.label)}</span>${hint}`;
}
function fmItemHtml(it) {
  return fmValueHtml(it) + `<span class="fm-check">${ic('check', 14)}</span>`;
}

function openFloatMenu(anchor, cfg, onPick) {
  if (_fm && _fm.anchor === anchor) { closeFloatMenu(); return; }
  closeFloatMenu();
  const el = document.createElement('div');
  el.className = 'float-menu';
  let filter = '';
  el.innerHTML = (cfg.searchable ? `<input class="fm-search" type="text" placeholder="${esc(t('dd.search'))}" autocomplete="off">` : '') + `<div class="fm-items"></div>`;
  document.body.appendChild(el);
  const itemsEl = el.querySelector('.fm-items');
  const renderItems = () => {
    const q = filter.trim().toLowerCase();
    const items = cfg.items.filter((it) => !q || String(it.label).toLowerCase().includes(q) || String(it.value).toLowerCase().includes(q));
    itemsEl.innerHTML = items.length
      ? items.map((it) => `<button type="button" class="fm-item ${it.value === cfg.value ? 'active' : ''} ${cfg.mono ? 'mono' : ''}" data-val="${esc(it.value)}">${fmItemHtml(it)}</button>`).join('')
      : `<div class="fm-empty">${t('dd.empty')}</div>`;
    itemsEl.querySelectorAll('.fm-item').forEach((b) => {
      b.onclick = (e) => {
        e.stopPropagation();
        const v = b.dataset.val;
        closeFloatMenu();
        onPick(v);
      };
    });
  };
  renderItems();
  const r = anchor.getBoundingClientRect();
  const mw = el.offsetWidth, mh = el.offsetHeight;
  let left = cfg.align === 'right' ? r.right - mw : r.left;
  left = Math.max(8, Math.min(left, window.innerWidth - mw - 8));
  let top = r.bottom + 6;
  if (top + mh > window.innerHeight - 8) top = Math.max(8, r.top - mh - 6);
  el.style.left = left + 'px';
  el.style.top = top + 'px';
  el.style.minWidth = Math.max(r.width, 200) + 'px';
  anchor.classList.add('open');
  const search = el.querySelector('.fm-search');
  if (search) {
    search.oninput = () => { filter = search.value; renderItems(); };
    setTimeout(() => search.focus(), 20);
  }
  const onDoc = (e) => { if (!el.contains(e.target) && !anchor.contains(e.target)) closeFloatMenu(); };
  const onScroll = (e) => { if (!el.contains(e.target)) closeFloatMenu(); };
  document.addEventListener('mousedown', onDoc, true);
  window.addEventListener('resize', closeFloatMenu);
  window.addEventListener('scroll', onScroll, true);
  _fm = { el, anchor, onDoc, onScroll };
}

// dropdown registry for settings-like pages
const DD = {};
function ddButton(id, attrs = '') {
  return `<button type="button" class="dd-btn" id="${id}"${attrs ? ' ' + attrs : ''}><span class="dd-val" id="${id}-val"></span><span class="dd-chev">${ic('chevronDown', 14)}</span></button>`;
}
function ddSet(id, cfg) { DD[id] = cfg; }
function ddRender(id) {
  const c = DD[id];
  const el = $('#' + id + '-val');
  if (!c || !el) return;
  const it = c.items.find((x) => x.value === c.value);
  el.innerHTML = it ? fmValueHtml(it) : `<span class="muted">-</span>`;
}
function ddBind(id) {
  const btn = $('#' + id);
  const c = DD[id];
  if (!btn || !c) return;
  btn.onclick = (e) => {
    e.stopPropagation();
    openFloatMenu(btn, c, (v) => {
      c.value = v;
      ddRender(id);
      if (c.onChange) c.onChange(v);
    });
  };
  ddRender(id);
}

// number spinner
function spin(id, value, attrs = '') {
  return `<div class="spin"><input id="${id}" type="number" value="${esc(value)}" ${attrs}><div class="spin-btns"><button type="button" tabindex="-1" data-spin="${id}" data-dir="1">${ic('chevronUp', 10)}</button><button type="button" tabindex="-1" data-spin="${id}" data-dir="-1">${ic('chevronDown', 10)}</button></div></div>`;
}
function bindSpins(root = document) {
  $$('.spin-btns button', root).forEach((b) => {
    b.onclick = () => {
      const inp = $('#' + b.dataset.spin);
      if (!inp) return;
      const step = parseFloat(inp.step) || 1;
      let v = parseFloat(inp.value);
      if (isNaN(v)) v = parseFloat(inp.min) || 0;
      v = Math.round((v + step * parseInt(b.dataset.dir, 10)) * 1000) / 1000;
      const mn = inp.min !== '' ? parseFloat(inp.min) : -Infinity;
      const mx = inp.max !== '' ? parseFloat(inp.max) : Infinity;
      v = Math.max(mn, Math.min(mx, v));
      inp.value = v;
      inp.dispatchEvent(new Event('change', { bubbles: true }));
    };
  });
}

// ---------- window bridge ----------

function pyApi() {
  return (window.pywebview && window.pywebview.api) ? window.pywebview.api : null;
}

function themeMeta(id) {
  return THEMES.find((th) => th.id === id) || THEMES[0];
}
function themeItems() {
  return THEMES.map((th) => ({ value: th.id, label: LANG === 'en' ? th.en : th.ru, swatch: { bg: th.bg, accent: th.accent } }));
}

function applyTheme(theme) {
  const meta = themeMeta(theme);
  document.documentElement.dataset.theme = meta.id;
  if (APP) APP.theme = meta.id;
  renderChrome();
}
async function setTheme(theme) {
  applyTheme(theme);
  try { APP = await api('PUT', '/api/settings', { theme: themeMeta(theme).id }); } catch (e) { /* silent */ }
  if (DD['s-theme']) { DD['s-theme'].value = themeMeta(theme).id; ddRender('s-theme'); }
}

function applyLayout(layout) {
  const l = LAYOUTS.includes(layout) ? layout : 'console';
  document.documentElement.dataset.layout = l;
  if (APP) APP.layout = l;
}
async function setLayout(layout) {
  applyLayout(layout);
  try { APP = await api('PUT', '/api/settings', { layout: document.documentElement.dataset.layout }); } catch (e) { /* silent */ }
}

function applyScale(scale) {
  const v = (() => { const n = parseFloat(scale); return isNaN(n) ? 1 : Math.min(1.5, Math.max(0.75, n)); })();
  document.documentElement.style.zoom = Math.abs(v - 1) < 0.001 ? '' : String(v);
  if (APP) APP.ui_scale = v;
}
async function setScale(scale) {
  applyScale(scale);
  try { APP = await api('PUT', '/api/settings', { ui_scale: APP.ui_scale }); } catch (e) { /* silent */ }
}

async function setLang(lang) {
  LANG = lang === 'en' ? 'en' : 'ru';
  if (APP) APP.ui_language = LANG;
  closeFloatMenu();
  renderChrome();
  try { APP = await api('PUT', '/api/settings', { ui_language: LANG }); } catch (e) { /* silent */ }
  await refreshRoute();
}

async function toggleMax() {
  const a = pyApi();
  if (!a || !a.toggle_maximize) return;
  try {
    const st = await a.toggle_maximize();
    document.body.classList.toggle('maximized', !!st);
    const tb = $('#titlebar');
    if (st) tb.classList.remove('pywebview-drag-region'); else tb.classList.add('pywebview-drag-region');
    renderChrome();
  } catch (e) { /* ignore */ }
}

function openThemeMenu(anchor) {
  const cur = document.documentElement.dataset.theme;
  openFloatMenu(anchor, { items: themeItems(), value: cur, align: 'right' }, (v) => setTheme(v));
}

function renderChrome() {
  document.documentElement.lang = LANG;
  $('#tb-nav a[data-nav="batches"]').textContent = t('nav.videos');
  $('#tb-nav a[data-nav="editor"]').textContent = t('nav.editor');
  $('#tb-nav a[data-nav="settings"]').textContent = t('nav.settings');
  highlightNav();
  const meta = themeMeta(document.documentElement.dataset.theme);
  $('#btn-theme').innerHTML = ic(meta.dark ? 'sun' : 'moon');
  $('#btn-theme').dataset.tip = t('tb.theme');
  $('#btn-lang').textContent = LANG.toUpperCase();
  $('#btn-lang').dataset.tip = t('tb.lang');
  $('#btn-min').innerHTML = ic('minus'); $('#btn-min').dataset.tip = t('tb.min');
  const maxed = document.body.classList.contains('maximized');
  $('#btn-max').innerHTML = ic(maxed ? 'restore' : 'square'); $('#btn-max').dataset.tip = maxed ? t('tb.restore') : t('tb.max');
  $('#btn-close').innerHTML = ic('x'); $('#btn-close').dataset.tip = t('tb.close');
  const scrollBtn = $('#scroll-bottom');
  if (scrollBtn) {
    scrollBtn.innerHTML = ic('chevronDown');
    scrollBtn.dataset.tip = t('tip.scrollBottom');
  }
  const folderBtn = $('#render-folder');
  if (folderBtn) {
    folderBtn.innerHTML = ic('folder', 16);
    folderBtn.dataset.tip = t('tip.openFolder');
  }
  $('#drop-text').textContent = t('drop.title');
  $('#drop-icon').innerHTML = ic('upload');
  $('#brand-mark').innerHTML = MARK_SVG;
}

function setupTitlebar() {
  const tb = $('#titlebar');
  tb.addEventListener('mousedown', (e) => {
    if (e.target.closest('button, a, input, select')) e.stopPropagation();
  });
  tb.addEventListener('dblclick', (e) => {
    if (e.target.closest('button, a')) return;
    toggleMax();
  });
  $('#btn-min').onclick = () => { const a = pyApi(); if (a && a.minimize) a.minimize(); };
  $('#btn-max').onclick = toggleMax;
  $('#btn-close').onclick = () => { const a = pyApi(); if (a && a.close) a.close(); else window.close(); };
  $('#btn-theme').onclick = (e) => { e.stopPropagation(); openThemeMenu($('#btn-theme')); };
  $('#btn-lang').onclick = () => setLang(LANG === 'ru' ? 'en' : 'ru');
  $('#resize-grip').addEventListener('mousedown', startResize);
}

let resizing = false;
function startResize(e) {
  const a = pyApi();
  if (!a || !a.resize || resizing) return;
  e.preventDefault();
  resizing = true;
  const startX = e.screenX, startY = e.screenY;
  const startW = window.innerWidth, startH = window.innerHeight;
  let raf = null, last = null;
  const onMove = (ev) => {
    last = [startW + (ev.screenX - startX), startH + (ev.screenY - startY)];
    if (!raf) raf = requestAnimationFrame(() => { raf = null; if (last) a.resize(last[0], last[1]); });
  };
  const onUp = () => {
    resizing = false;
    window.removeEventListener('mousemove', onMove);
    window.removeEventListener('mouseup', onUp);
  };
  window.addEventListener('mousemove', onMove);
  window.addEventListener('mouseup', onUp);
}

// ---------- drag & drop ----------

let dragDepth = 0;
function hasFiles(e) {
  return e.dataTransfer && Array.from(e.dataTransfer.types || []).includes('Files');
}
function showDropOverlay(show) {
  $('#drop-overlay').classList.toggle('hidden', !show);
}
function setupDnd() {
  window.addEventListener('dragenter', (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault();
    dragDepth++;
    showDropOverlay(true);
  });
  window.addEventListener('dragover', (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = 'copy';
  });
  window.addEventListener('dragleave', (e) => {
    if (!hasFiles(e)) return;
    dragDepth = Math.max(0, dragDepth - 1);
    if (!dragDepth) showDropOverlay(false);
  });
  window.addEventListener('drop', (e) => {
    if (hasFiles(e)) e.preventDefault();
    dragDepth = 0;
    showDropOverlay(false);
  });
}

// ---------- router ----------

let route = { name: 'videos' };
let pollTimer = null;

function parseHash() {
  const h = location.hash || '#/';
  if (h.startsWith('#/batch/')) return { name: 'batch', id: parseInt(h.slice(8), 10) };
  if (h === '#/editor' || h.startsWith('#/editor/')) {
    const id = parseInt(h.slice(9), 10);
    return { name: 'editor', id: isNaN(id) ? null : id };
  }
  if (h === '#/settings') return { name: 'settings' };
  if (h === '#/dev') return { name: 'dev' };
  return { name: 'videos' };
}

function highlightNav() {
  const target = route.name === 'editor' ? 'editor' : (route.name === 'settings' || route.name === 'dev') ? 'settings' : 'batches';
  $$('.tb-nav a').forEach((a) => a.classList.toggle('active', a.dataset.nav === target));
}

function mount(html) {
  const app = $('#app');
  app.innerHTML = html;
  app.scrollTop = 0;
}

async function refreshRoute() {
  if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
  filesDragId = null;
  edLeave();
  closeFloatMenu();
  hideTip();
  const fabWrap = $('#render-fab-wrap');
  if (fabWrap) { fabWrap.classList.add('hidden'); fabWrap.classList.remove('open'); }
  route = parseHash();
  highlightNav();
  updateScrollBottom();
  if (route.name === 'videos') await renderBatches();
  else if (route.name === 'batch') await openBatch(route.id);
  else if (route.name === 'editor') await renderEditor(route.id);
  else if (route.name === 'settings') await renderSettings();
  else if (route.name === 'dev') await renderDev();
}

window.addEventListener('hashchange', refreshRoute);
window.addEventListener('scroll', hideTip, true);

function setupFab() {
  const wrap = $('#render-fab-wrap');
  if (!wrap) return;
  wrap.addEventListener('mouseenter', () => wrap.classList.add('open'));
  wrap.addEventListener('mouseleave', () => wrap.classList.remove('open'));
  wrap.addEventListener('focusin', () => wrap.classList.add('open'));
  wrap.addEventListener('focusout', () => wrap.classList.remove('open'));
}

function updateScrollBottom() {
  const btn = $('#scroll-bottom');
  if (!btn) return;
  const main = $('#app');
  const show = route.name === 'batch' && main && main.scrollHeight - main.scrollTop - main.clientHeight > 24;
  btn.classList.toggle('hidden', !show);
}

function setupScrollBottom() {
  const btn = $('#scroll-bottom');
  const main = $('#app');
  if (!btn || !main) return;
  btn.onclick = () => {
    const start = main.scrollTop;
    const dist = main.scrollHeight - main.clientHeight - start;
    if (dist <= 0) return;
    const dur = 240;
    const t0 = performance.now();
    const step = (now) => {
      const p = Math.min(1, (now - t0) / dur);
      main.scrollTop = start + dist * (1 - Math.pow(1 - p, 3));
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  main.addEventListener('scroll', updateScrollBottom, { passive: true });
  window.addEventListener('resize', updateScrollBottom);
}

async function boot() {
  renderChrome();
  setupTitlebar();
  setupDnd();
  setupFab();
  setupScrollBottom();
  try {
    APP = await api('GET', '/api/settings');
  } catch (e) {
    APP = { theme: 'gold', layout: 'console', ui_language: 'ru', ui_scale: 1, preset_mbps: { quality: 28, balance: 20, size: 13 }, render_speed: 3.2, quality_presets: {} };
  }
  LANG = APP.ui_language === 'en' ? 'en' : 'ru';
  applyTheme(APP.theme);
  applyLayout(APP.layout);
  applyScale(APP.ui_scale);
  await refreshRoute();
  if (APP && APP.tutorial_done === false) openTutorial();
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
else boot();

// ---------- videos list ----------

async function renderBatches() {
  let data;
  try { data = await api('GET', '/api/batches'); } catch (e) { data = { batches: [] }; }
  const rows = data.batches.map((b) => {
    const color = BATCH_STATUS[b.status] || 'muted';
    const meta = [];
    if (b.files_count) meta.push(t('videos.files', { n: b.files_count }));
    if (b.source_seconds) meta.push(t('videos.src', { v: fmtDur(b.source_seconds) }));
    if (b.output_duration) meta.push(t('videos.out', { v: fmtDur(b.output_duration) }));
    if (b.output_size) meta.push(fmtSize(b.output_size));
    if (meta.length) meta.push(fmtTime(b.created_at));
    return `<div class="batch-row" data-id="${b.id}">
      <div class="b-row-main">
        <div class="b-name">${esc(b.name || '-')}</div>
        ${meta.length ? `<div class="b-meta">${esc(meta.join(' · '))}</div>` : ''}
      </div>
      <div class="b-right">
        <span class="status ${color}"><span class="dot"></span>${t('status.' + b.status)}</span>
        <button class="icon-btn danger" data-del="${b.id}" data-tip="${esc(t('videos.remove'))}">${ic('trash')}</button>
        <span class="chev">${ic('chevronRight')}</span>
      </div>
    </div>`;
  }).join('');
  const body = rows || `<div class="empty">${ic('film', 26)}<div class="empty-title">${t('videos.emptyTitle')}</div><div class="empty-hint">${t('videos.emptyHint')}</div></div>`;
  mount(`<div class="page view">
    <div class="page-head"><h1 class="page-title">${t('nav.videos')}</h1><button class="btn primary" id="new-batch">${ic('plus')}${t('videos.new')}</button></div>
    <div id="batch-list">${body}</div>
  </div>`);
  $('#new-batch').onclick = createBatchModal;
  $$('.batch-row').forEach((row) => {
    row.onclick = (e) => { if (e.target.closest('[data-del]')) return; location.hash = '#/batch/' + row.dataset.id; };
  });
  $$('[data-del]').forEach((btn) => {
    btn.onclick = (e) => { e.stopPropagation(); confirmDeleteBatch(parseInt(btn.dataset.del, 10)); };
  });
}

function createBatchModal() {
  openModal(t('new.title'), `
    <label>${t('new.name')}<input id="nb-name" type="text" placeholder="${t('new.ph')}" autocomplete="off"></label>
    <div class="modal-actions"><button class="btn" data-close>${t('common.cancel')}</button><button class="btn primary" id="nb-create">${t('new.create')}</button></div>`,
    (modal, close) => {
      const inp = modal.querySelector('#nb-name');
      setTimeout(() => inp.focus(), 30);
      const create = async () => {
        try {
          const res = await api('POST', '/api/batches', { name: inp.value.trim() });
          close();
          location.hash = '#/batch/' + res.id;
        } catch (e) { toast(e.message, 'error'); }
      };
      modal.querySelector('#nb-create').onclick = create;
      inp.onkeydown = (e) => { if (e.key === 'Enter') create(); };
    });
}

function confirmDeleteBatch(id) {
  openModal(t('del.title'), `
    <div class="m-text">${t('del.text')}</div>
    <div class="modal-actions"><button class="btn" data-close>${t('common.cancel')}</button><button class="btn danger" id="del-yes">${t('del.yes')}</button></div>`,
    (modal, close) => {
      modal.querySelector('#del-yes').onclick = async () => {
        try { await api('DELETE', `/api/batches/${id}`); close(); await renderBatches(); }
        catch (e) { toast(e.message, 'error'); }
      };
    });
}

// ---------- batch page ----------

let bs = null;
let bsSigs = {};
let settingsBound = false;
let saveTimer = null;

async function openBatch(id) {
  bs = null;
  bsSigs = {};
  settingsBound = false;
  let data;
  try { data = await api('GET', `/api/batches/${id}/state`); }
  catch (e) { mount(`<div class="page"><div class="empty"><div class="empty-title">${t('videos.emptyTitle')}</div></div></div>`); return; }
  bs = data;
  mount(batchShellHtml());
  bindBatchShell();
  applyBatchState(data, true);
  pollTimer = setInterval(pollBatch, 1200);
}

async function pollBatch() {
  if (!bs || route.name !== 'batch') return;
  try {
    const data = await api('GET', `/api/batches/${route.id}/state`);
    applyBatchState(data, false);
  } catch (e) { /* transient */ }
  const nameInput = $('#b-name');
  if (nameInput && document.activeElement !== nameInput && !nameInput.dataset.dirty && bs && nameInput.value !== (bs.batch.name || '')) {
    nameInput.value = bs.batch.name || '';
  }
  pollConsole();
}

function batchShellHtml() {
  const layout = LAYOUTS.includes(document.documentElement.dataset.layout) ? document.documentElement.dataset.layout : 'console';
  const files = `<section class="panel panel-files" id="sec-files">
      <div class="panel-head files-head">
        <h2 class="panel-title">${t('files.title')} <span class="count" id="files-count"></span></h2>
        <div class="files-actions">
          <button class="btn primary sm hidden" id="btn-analyze" type="button" data-tip="${esc(t('tip.analyze'))}">${ic('play', 13)}${t('files.analyze')}</button>
          <button class="btn sm" id="btn-add-files">${ic('plus')}${t('files.add')}</button>
          <button class="btn ghost sm hidden" id="btn-reverse-files" type="button" data-tip="${esc(t('tip.filesReverse'))}" data-tip-head="${esc(t('files.reverse'))}">${ic('swap', 13)}${t('files.reverse')}</button>
        </div>
      </div>
      <div id="files-list"></div>
    </section>`;
  const settingsPanel = `<section class="panel panel-set" id="sec-set">
      <div class="panel-head"><h2 class="panel-title">${t('set.title')}</h2><span id="set-saved" class="muted sm"></span></div>
      <div class="set-row">
        <div class="field">
          <span class="field-label" data-tip="${esc(t('tip.target'))}">${t('set.target')}</span>
          <div class="target-wrap">${spin('f-target', '', 'min="0" step="1"')}<span class="unit">${t('set.min')}</span>
            <div class="seg" id="f-tmode" style="margin-left:4px" data-tip="${esc(t('tip.tmode'))}"><button type="button" data-tm="manual">${t('set.tmode.manual')}</button><button type="button" data-tm="auto">${t('set.tmode.auto')}</button></div>
          </div>
          <div class="src-rt" id="target-auto"></div>
          <div class="src-rt" id="src-rt"></div>
        </div>
        <div class="field">
          <span class="field-label" data-tip="${esc(t('tip.quality'))}">${t('set.quality')} <span class="panel-hint">${t('set.qhint')}</span></span>
          <div class="presets" id="f-presets"></div>
        </div>
      </div>
      <div class="field" style="margin-bottom:14px">
        <span class="field-label" data-tip="${esc(t('tip.gains'))}">${t('set.gains')}</span>
        <div class="gains" id="gains-box"></div>
      </div>
      <details class="quiet" id="adv-details">
        <summary><span class="chev">${ic('chevronRight', 13)}</span>${t('set.advanced')}</summary>
        <div class="adv-grid">
          <label class="field"><span class="field-label" data-tip="${esc(t('tip.fade'))}">${t('set.fade')}</span>${spin('f-fade', '', 'min="0" max="0.5" step="0.05"')}</label>
          <label class="field"><span class="field-label" data-tip="${esc(t('tip.pauseSplit'))}">${t('set.pauseSplit')}</span>${spin('f-pause_split', '', 'min="0.5" step="0.5"')}</label>
          <label class="field"><span class="field-label" data-tip="${esc(t('tip.maxScene'))}">${t('set.maxScene')}</span>${spin('f-max_scene', '', 'min="20" step="10"')}</label>
          <label class="field"><span class="field-label" data-tip="${esc(t('tip.minScene'))}">${t('set.minScene')}</span>${spin('f-min_scene', '', 'min="0" step="1"')}</label>
          <label class="field"><span class="field-label" data-tip="${esc(t('tip.padBefore'))}">${t('set.padBefore')}</span>${spin('f-pad_before', '', 'min="0" step="0.1"')}</label>
          <label class="field"><span class="field-label" data-tip="${esc(t('tip.padAfter'))}">${t('set.padAfter')}</span>${spin('f-pad_after', '', 'min="0" step="0.1"')}</label>
        </div>
        <div class="adv-hint">${t('set.advHint')}</div>
      </details>
    </section>`;
  const scenes = `<section class="panel panel-scenes" id="sec-scenes"><div class="panel-head"><h2 class="panel-title">${t('sc.title')}</h2></div><div id="scenes-body"></div></section>`;
  const result = `<section class="panel panel-result hidden" id="sec-result"><div id="result-body"></div></section>`;
  const events = `<section class="panel panel-events" id="sec-events"><details class="quiet" id="ev-details"><summary><span class="chev">${ic('chevronRight', 13)}</span><span data-tip="${esc(t('tip.events'))}">${t('ev.title')}</span></summary><div id="events-body" class="events"></div></details></section>`;
  const consolePanel = `<section class="panel panel-events panel-console" id="sec-console">
      <details class="quiet" id="con-details">
        <summary><span class="chev">${ic('chevronRight', 13)}</span><span data-tip="${esc(t('tip.console'))}">${t('con.title')}</span></summary>
        <div class="con-bar">
          <label class="con-filter"><input type="checkbox" id="con-err"><span>${t('con.errorsOnly')}</span></label>
          <span class="flex1"></span>
          <button class="btn ghost sm" id="con-copy">${ic('copy', 13)}${t('con.copy')}</button>
          <button class="btn ghost sm" id="con-open">${ic('folder', 13)}${t('con.open')}</button>
        </div>
        <div id="con-log" class="con-log"></div>
      </details>
    </section>`;
  const summary = `<div id="b-summary" class="summary-strip">
      <div class="sum-cell"><span class="sum-label">${t('sum.source')}</span><span class="sum-val" id="sum-source">-</span><span class="sum-sub" id="sum-source-sub"></span></div>
      <div class="sum-cell main"><span class="sum-label">${t('sum.selected')}</span><span class="sum-val" id="sum-selected">-</span><span class="sum-sub" id="sum-selected-sub"></span></div>
      <div class="sum-cell"><span class="sum-label">${t('sum.clips')}</span><span class="sum-val" id="sum-clips">0</span><span class="sum-sub">${t('sum.clipsSub')}</span></div>
      <div class="sum-cell"><span class="sum-label">${t('sum.preset')}</span><span class="sum-val" id="sum-preset" style="font-size:15px;font-family:inherit;font-weight:600;padding-top:7px">-</span><span class="sum-sub" id="sum-preset-sub"></span></div>
    </div>`;
  let body;
  if (layout === 'console') {
    body = `<div class="console-grid"><div class="console-left">${files}${settingsPanel}${result}${events}${consolePanel}</div><div class="console-right">${scenes}</div></div>`;
  } else {
    body = `${summary}<div class="batch-grid">${files}${settingsPanel}${scenes}${result}${events}${consolePanel}</div>`;
  }
  return `<div class="page view batch-page">
    <div class="batch-head">
      <button class="btn ghost sm" id="btn-back">${ic('chevronLeft')}${t('batch.back')}</button>
      <input id="b-name" class="batch-name" placeholder="${t('batch.namePh')}" autocomplete="off">
      <span id="b-status"></span>
    </div>
    <div id="b-banners"></div>
    ${body}
  </div>`;
}

function bindBatchShell() {
  $('#btn-back').onclick = () => { location.hash = '#/'; };
  const nameInput = $('#b-name');
  nameInput.value = bs.batch.name || '';
  nameInput.addEventListener('input', () => { nameInput.dataset.dirty = '1'; });
  const saveName = async () => {
    delete nameInput.dataset.dirty;
    if (nameInput.value.trim() === (bs.batch.name || '')) return;
    try {
      const st = await api('PATCH', `/api/batches/${route.id}`, { name: nameInput.value.trim() });
      applyBatchState(st, false);
    } catch (e) { toast(e.message, 'error'); }
  };
  nameInput.addEventListener('change', saveName);
  nameInput.addEventListener('keydown', (e) => { if (e.key === 'Enter') nameInput.blur(); });
  $('#btn-add-files').onclick = pickAndAdd;
  const analyzeBtn = $('#btn-analyze');
  if (analyzeBtn) analyzeBtn.onclick = startAnalysis;
  const reverseFiles = $('#btn-reverse-files');
  if (reverseFiles) reverseFiles.onclick = () => saveFileOrder((bs.files || []).map((f) => f.id).reverse());
  bindSpins($('#app'));
  fillBatchSettingsForm();
  bindConsole();
}

async function pickAndAdd() {
  let paths = [];
  try {
    const a = pyApi();
    if (a && a.pick_files) paths = await a.pick_files();
    else paths = (await api('POST', '/api/pick-files')).paths || [];
  } catch (e) { toast(e.message, 'error'); return; }
  if (paths && paths.length) await addFiles(paths);
}

function translateSkip(reason) {
  const map = { 'файл не найден': 'skip.notFound', 'уже в партии': 'skip.dupe', 'уже в видео': 'skip.dupe', 'некорректный путь': 'skip.badPath', 'ошибка чтения файла': 'skip.probe', 'нет аудиодорожек': 'skip.noAudio' };
  return map[reason] ? t(map[reason]) : reason;
}

async function addFiles(paths) {
  const clean = (paths || []).map((p) => String(p || '').trim()).filter(Boolean);
  if (!clean.length) return;
  try {
    const res = await api('POST', `/api/batches/${route.id}/files`, { paths: clean });
    if (res.skipped && res.skipped.length) {
      toast(t('toast.skipped', { list: res.skipped.map((s) => `${String(s.path).split(/[\\/]/).pop()} · ${translateSkip(s.reason)}`).join('; ') }), 'warn');
    }
    if (res.state) applyBatchState(res.state, false);
  } catch (e) { toast(e.message, 'error'); }
}

function trackMetaText(tk) {
  if (!tk) return '';
  const parts = [];
  if (tk.codec) parts.push(String(tk.codec).toUpperCase());
  const ch = tk.channel_layout || (tk.channels ? String(tk.channels) + (LANG === 'en' ? ' ch' : ' кан.') : '');
  if (ch) parts.push(ch);
  const lang = String(tk.language || '').trim();
  if (lang && !/^(und|unknown)$/i.test(lang)) parts.push(lang);
  if (tk.title) parts.push(String(tk.title));
  return parts.join(' · ');
}

function renderGains(d) {
  const box = $('#gains-box');
  if (!box || !d) return;
  const files = d.files || [];
  if (!files.length) {
    box.className = 'gains';
    box.innerHTML = `<div class="gains-empty muted sm">${esc(t('gains.empty'))}</div>`;
    return;
  }
  const locked = ['rendering', 'archived'].includes(d.batch.status) || d.batch.stage === 'select'
    || files.some((f) => ['pending', 'analyzing'].includes(f.status));
  const n = (files[0].tracks || []).length;
  const shared = d.gains_shared !== false && files.every((f) => (f.tracks || []).length === n);
  const rowHtml = (prefix, i, role, val) => {
    const ign = role === 'ignore';
    const dis = locked || ign;
    return `<div class="gain ${ign ? 'is-ignore' : ''}">
      <span class="g-label" data-tip="${esc(t('tip.role'))}">${esc(t('files.track', { n: i + 1 }))}</span>
      <input type="range" id="${prefix}-gain-${i}" min="-12" max="12" step="1" value="${Number(val) || 0}" ${dis ? 'disabled' : ''}>
      <span class="g-val" id="${prefix}-gv-${i}">${fmtDb(Number(val) || 0)}</span>
    </div>`;
  };
  if (shared) {
    const first = files[0];
    const vals = first.gains || (d.batch.settings.sound.gains_db || []);
    box.className = 'gains';
    box.innerHTML = Array.from({ length: n }, (_, i) => {
      const allIgnore = files.every((f) => (f.roles || [])[i] === 'ignore');
      return rowHtml('sh', i, allIgnore ? 'ignore' : 'voice', vals[i] ?? 0);
    }).join('');
    for (let i = 0; i < n; i++) {
      const r = box.querySelector(`#sh-gain-${i}`);
      if (!r) continue;
      r.oninput = () => { const v = box.querySelector(`#sh-gv-${i}`); if (v) v.textContent = fmtDb(parseFloat(r.value)); };
      r.onchange = () => {
        const vals = Array.from({ length: n }, (_, k) => {
          const el = box.querySelector(`#sh-gain-${k}`);
          return el ? parseFloat(el.value) : 0;
        });
        saveGains({ gains_db: vals });
      };
    }
    return;
  }
  box.className = 'gains gains-per-file';
  box.innerHTML = files.map((f, fi) => {
    const roles = f.roles || [];
    const vals = f.gains || [];
    const rows = (f.tracks || []).map((_, i) => rowHtml(`pf${fi}`, i, roles[i] || 'ignore', vals[i] ?? 0)).join('');
    return `<div class="gains-group" data-gfid="${f.id}">
      <div class="gains-group-head" data-tip="${esc(f.path || f.name)}" data-tip-head="${esc(f.name)}">${esc(f.name)}</div>
      <div class="gains-group-rows">${rows}</div>
    </div>`;
  }).join('');
  files.forEach((f, fi) => {
    const count = (f.tracks || []).length;
    for (let i = 0; i < count; i++) {
      const r = box.querySelector(`#pf${fi}-gain-${i}`);
      if (!r) continue;
      r.oninput = () => { const v = box.querySelector(`#pf${fi}-gv-${i}`); if (v) v.textContent = fmtDb(parseFloat(r.value)); };
      r.onchange = () => {
        const vals = Array.from({ length: count }, (_, k) => {
          const el = box.querySelector(`#pf${fi}-gain-${k}`);
          return el ? parseFloat(el.value) : 0;
        });
        saveGains({ gains: { [f.id]: vals } });
      };
    }
  });
}

async function saveGains(payload) {
  try {
    const st = await api('PATCH', `/api/batches/${route.id}/gains`, payload);
    applyBatchState(st, false);
  } catch (e) {
    toast(e.message, 'error');
    if (bs) renderGains(bs);
  }
}

async function startAnalysis() {
  try {
    const st = await api('POST', `/api/batches/${route.id}/analyze`);
    applyBatchState(st, false);
    toast(t('toast.analysisStarted'));
  } catch (e) { toast(e.message, 'error'); }
}

async function changeTrackRole(fid, idx, value) {
  if (!bs) return;
  const f = (bs.files || []).find((x) => x.id === fid);
  if (!f) return;
  const oldRoles = (f.roles || []).slice();
  if (oldRoles[idx] === value) return;
  const newRoles = oldRoles.slice();
  newRoles[idx] = value;
  let confirm = false;
  if (f.status !== 'configured') {
    const ok = await confirmModal(t('tracks.confirmTitle'), t('tracks.confirmText'));
    if (!ok) { renderFiles(bs); return; }
    confirm = true;
  }
  try {
    const body = { roles: newRoles };
    if (confirm) body.confirm = true;
    const st = await api('PATCH', `/api/batches/${route.id}/files/${fid}/tracks`, body);
    applyBatchState(st, false);
  } catch (e) {
    toast(e.message, 'error');
    renderFiles(bs);
  }
}

function fillBatchSettingsForm() {
  const b = bs.batch, s = b.settings;
  $('#f-target').value = b.target_minutes;
  $('#f-fade').value = s.sound.fade_seconds;
  $('#f-pause_split').value = s.scene.pause_split;
  $('#f-max_scene').value = s.scene.max_scene;
  $('#f-min_scene').value = s.scene.min_scene;
  $('#f-pad_before').value = s.scene.pad_before;
  $('#f-pad_after').value = s.scene.pad_after;
  renderTargetMode();
  const tmSeg = $('#f-tmode');
  if (tmSeg) {
    tmSeg.onclick = (e) => {
      const btn = e.target.closest('button[data-tm]');
      if (!btn || (bs.batch.target_mode || 'manual') === btn.dataset.tm) return;
      bs.batch.target_mode = btn.dataset.tm;
      renderTargetMode();
      saveBatchSettings();
    };
  }
  renderPresets();
  if (!settingsBound) {
    settingsBound = true;
    for (const id of ['f-target', 'f-fade', 'f-pause_split', 'f-max_scene', 'f-min_scene', 'f-pad_before', 'f-pad_after']) {
      $('#' + id).addEventListener('change', saveBatchSettings);
    }
  }
}

function estimatePreset(presetKey, d) {
  if (!APP || !APP.preset_mbps) return null;
  const probed = (d.files || []).filter((f) => f.fps && f.width && f.height && f.status !== 'error');
  if (!probed.length) return null;
  const ref = probed[0];
  const factor = Math.min(2.5, Math.max(0.2, (ref.width * ref.height * ref.fps) / (1920 * 1080 * 60)));
  const mbps = (APP.preset_mbps[presetKey] || 20) * factor;
  const seconds = d.totals.selected_seconds > 0 ? d.totals.selected_seconds : (d.batch.target_minutes * 60);
  if (!seconds) return { size: fmtSize(0), time: t('set.estFast') };
  const sizeBytes = mbps * 1e6 / 8 * seconds;
  const speed = APP.render_speed || 3.2;
  const clips = d.totals.clips || Math.max(1, Math.ceil(seconds / 90));
  const renderSec = seconds / speed + clips * 1.5 + 15;
  const timeTxt = renderSec < 90 ? t('set.estFast') : `${Math.round(renderSec / 60)} ${t('set.min')}`;
  return { size: fmtSize(sizeBytes), time: timeTxt };
}

function renderTargetMode() {
  if (!bs) return;
  const mode = bs.batch.target_mode || 'manual';
  $$('#f-tmode button').forEach((b) => b.classList.toggle('active', b.dataset.tm === mode));
  const inp = $('#f-target');
  if (inp) inp.disabled = mode === 'auto';
}

function renderPresets() {
  const cur = bs.batch.quality_preset;
  const box = $('#f-presets');
  if (!box) return;
  box.innerHTML = PRESETS.map((k) => {
    const est = estimatePreset(k, bs);
    const sub = est ? t('set.est', { size: est.size, time: est.time }) : t('set.await');
    return `<button type="button" class="preset ${k === cur ? 'active' : ''}" data-preset="${k}" data-tip="${esc(sub)}">
      <div class="p-name">${t('set.p.' + k)}</div>
      <div class="p-sub">${esc(sub)}</div>
    </button>`;
  }).join('');
  $$('.preset', box).forEach((btn) => {
    btn.onclick = () => {
      if (bs.batch.quality_preset === btn.dataset.preset) return;
      bs.batch.quality_preset = btn.dataset.preset;
      renderPresets();
      saveBatchSettings();
    };
  });
}

function collectBatchSettings() {
  return {
    target_minutes: parseFloat($('#f-target').value),
    target_mode: bs.batch.target_mode || 'manual',
    quality_preset: bs.batch.quality_preset,
    settings: {
      scene: {
        pause_split: parseFloat($('#f-pause_split').value),
        max_scene: parseFloat($('#f-max_scene').value),
        min_scene: parseFloat($('#f-min_scene').value),
        pad_before: parseFloat($('#f-pad_before').value),
        pad_after: parseFloat($('#f-pad_after').value),
      },
      sound: {
        fade_seconds: parseFloat($('#f-fade').value),
      },
    },
  };
}

function saveBatchSettings() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(async () => {
    const ind = $('#set-saved');
    if (ind) { ind.textContent = t('set.saving'); ind.dataset.busy = '1'; }
    try {
      const st = await api('PATCH', `/api/batches/${route.id}`, collectBatchSettings());
      bs = st;
      applyBatchState(st, false);
      const busy = st.batch.status !== 'rendering' && st.batch.stage === 'select';
      if (ind && !busy) {
        ind.dataset.busy = '0';
        ind.textContent = t('set.saved');
        setTimeout(() => { if (ind && ind.textContent === t('set.saved')) ind.textContent = ''; }, 1600);
      }
    } catch (e) {
      if (ind) { ind.dataset.busy = '0'; ind.textContent = ''; }
      toast(e.message, 'error');
    }
  }, 350);
}

function notifyTransitions(prev, d) {
  const pf = {};
  (prev.files || []).forEach((f) => { pf[f.id] = f; });
  for (const f of d.files || []) {
    const old = pf[f.id];
    if (!old) continue;
    if (old.status === 'analyzing' && f.status === 'ready') {
      if (old.stage === 'rate' && d.has_key) toast(t('notif.ratingDone', { name: f.name }), 'ok');
      else toast(t('notif.analysisDone', { name: f.name }), 'ok');
    } else if (old.status !== 'error' && f.status === 'error') {
      toast(t('notif.analysisError', { name: f.name }), 'error');
    } else if ((old.status === 'analyzing' || old.status === 'pending') && f.status === 'cancelled') {
      toast(t('notif.analysisCancelled', { name: f.name }), 'warn');
    }
  }
  const pb = prev.batch, nb = d.batch;
  if (pb.id === nb.id && pb.status !== nb.status) {
    if (nb.status === 'done' && d.output) {
      toast(t('notif.renderDone', { name: nb.name || '-', min: fmtMin(d.output.duration || 0), size: fmtSize(d.output.size) }), 'ok');
    } else if (pb.status === 'rendering' && nb.status === 'review') {
      if (nb.error) toast(t('notif.renderError'), 'error');
      else toast(t('notif.renderCancelled'), 'warn');
    }
  }
}

function updateSummary(d) {
  const srcSec = (d.files || []).reduce((a, f) => a + (f.duration || 0), 0);
  const nVid = (d.files || []).filter((f) => f.duration).length;
  setText('#sum-source', srcSec ? fmtDur(srcSec) : '-');
  setText('#sum-source-sub', nVid ? t('sum.videos', { n: nVid }) : '');
  setText('#sum-selected', `${fmtMin(d.totals.selected_seconds)} / ${d.totals.target_minutes}`);
  setText('#sum-selected-sub', `${t('set.min')} · ${t('sc.clips', { n: d.totals.clips })}`);
  setText('#sum-clips', String(d.totals.clips));
  setText('#sum-preset', t('set.p.' + d.batch.quality_preset));
  const cq = (APP && APP.quality_presets && APP.quality_presets[d.batch.quality_preset]) ? APP.quality_presets[d.batch.quality_preset].cq : '';
  setText('#sum-preset-sub', cq !== '' ? `CQ ${cq}` : '');
  const rt = $('#src-rt');
  if (rt) {
    const txt = srcSec ? `${t('set.srcRuntime')}: ${fmtDur(srcSec)}${nVid ? ' · ' + t('sum.videos', { n: nVid }) : ''}` : '';
    if (rt.textContent !== txt) rt.textContent = txt;
  }
  const tm = d.batch.target_mode || 'manual';
  const ta = $('#target-auto');
  if (ta) {
    let txt = '';
    if (tm === 'auto') {
      const info = d.totals.target_info || {};
      txt = t('set.autoInfo', { min: fmtMin((d.totals.target_minutes || 0) * 60) });
      if (info.threshold != null) txt += ' · ' + t('set.autoThreshold', { v: Number(info.threshold).toFixed(1) });
    }
    if (ta.textContent !== txt) ta.textContent = txt;
  }
  const ind = $('#set-saved');
  if (ind) {
    if (d.batch.status !== 'rendering' && d.batch.stage === 'select') {
      ind.textContent = `${t('stage.select')} · ${Math.round(d.batch.progress || 0)}%`;
    } else if (ind.dataset.busy === '1') {
      ind.dataset.busy = '0';
      ind.textContent = '';
    }
  }
  const tmSeg = $('#f-tmode');
  if (tmSeg) {
    $$('button', tmSeg).forEach((b) => b.classList.toggle('active', b.dataset.tm === tm));
    const inp = $('#f-target');
    if (inp) inp.disabled = tm === 'auto';
  }
}

function renderBanners(data) {
  const el = $('#b-banners');
  if (!el) return;
  const b = data.batch;
  const err = b.error && b.status !== 'rendering' ? String(b.error) : '';
  let kind = '';
  if (b.status !== 'rendering' && b.stage === 'select') kind = 'select';
  else if (b.status === 'analyzing') kind = 'analyzing';
  const sig = JSON.stringify([err, kind]);
  if (bsSigs.banners !== sig) {
    bsSigs.banners = sig;
    let html = '';
    if (err) html += `<div class="note err">${ic('alert')}<span>${esc(err)}</span></div>`;
    if (kind) html += `<div class="note info sel-busy">${ic('rotateCw')}<div class="flex1"><div class="sel-busy-row"><span data-banner-stage></span><b data-banner-pct></b></div><div class="bar big"><div class="fill" data-banner-fill></div></div></div><button class="btn ghost sm" data-cancel-analysis data-tip="${esc(t('tip.cancelAnalysis'))}">${t('act.cancelAnalysis')}</button></div>`;
    el.innerHTML = html;
    const cancel = $('[data-cancel-analysis]', el);
    if (cancel) cancel.onclick = cancelBatchWork;
  }
  if (!kind) return;
  let stageTxt = '';
  let pct = 0;
  if (kind === 'select') {
    pct = Math.max(0, Math.min(100, Math.round(b.progress || 0)));
    stageTxt = t('stage.select') + (LANG === 'ru' && b.stage_detail ? ' · ' + b.stage_detail : '');
  } else {
    const active = (data.files || []).filter((f) => f.status === 'analyzing' || f.status === 'pending');
    const cur = active.find((f) => f.status === 'analyzing') || active[0];
    pct = active.length
      ? Math.round(active.reduce((a, f) => a + (f.status === 'analyzing' ? (f.progress || 0) : 0), 0) / active.length)
      : 0;
    const raw = cur && cur.stage ? (t('stage.' + cur.stage) === 'stage.' + cur.stage ? cur.stage : t('stage.' + cur.stage)) : t('stage.probe');
    stageTxt = raw + (LANG === 'ru' && cur && cur.stage_detail ? ' · ' + cur.stage_detail : '');
  }
  const stageEl = $('[data-banner-stage]', el);
  if (stageEl && stageEl.textContent !== stageTxt) stageEl.textContent = stageTxt;
  const pctEl = $('[data-banner-pct]', el);
  const pctTxt = pct + '%';
  if (pctEl && pctEl.textContent !== pctTxt) pctEl.textContent = pctTxt;
  const fill = $('[data-banner-fill]', el);
  if (fill) fill.style.transform = `scaleX(${pct / 100})`;
}

function applyBatchState(data, force) {
  const prev = bs;
  if (!force && prev && prev.batch && data.batch && prev.batch.id === data.batch.id) {
    try { notifyTransitions(prev, data); } catch (e) { /* ignore */ }
  }
  bs = data;
  const b = data.batch;

  const nameInput = $('#b-name');
  if (nameInput && document.activeElement !== nameInput && !nameInput.dataset.dirty && nameInput.value !== (b.name || '')) {
    nameInput.value = b.name || '';
  }
  const color = BATCH_STATUS[b.status] || 'muted';
  const stEl = $('#b-status');
  if (stEl) stEl.innerHTML = `<span class="status ${color}"><span class="dot"></span>${t('status.' + b.status)}</span>`;

  renderBanners(data);

  updateSummary(data);

  const analyzeBtn = $('#btn-analyze');
  if (analyzeBtn) {
    const needAnalyze = (data.files || []).some((f) => ['configured', 'error', 'cancelled'].includes(f.status));
    analyzeBtn.classList.toggle('hidden', !needAnalyze || b.status === 'archived');
    analyzeBtn.disabled = !data.can_analyze;
    analyzeBtn.dataset.tip = data.analyze_block_reason && !data.can_analyze ? data.analyze_block_reason : t('tip.analyze');
    analyzeBtn.dataset.tipHead = data.can_analyze ? t('files.analyze') : '';
  }

  const fSig = JSON.stringify([b.status, b.stage, data.can_analyze, data.files.map((f) => [f.id, f.status, f.stage, Math.round(f.progress), f.error, f.mode, f.duration, f.size, f.width, f.height, f.fps, f.audio_tracks, f.roles, f.gains, f.tracks])]);
  if (!filesDragId && (force || fSig !== bsSigs.files)) { bsSigs.files = fSig; renderFiles(data); }

  const gSig = JSON.stringify([b.status, b.stage, data.gains_shared, data.files.map((f) => [f.id, f.name, f.audio_tracks, f.roles, f.gains, (f.tracks || []).length])]);
  if (force || gSig !== bsSigs.gains) { bsSigs.gains = gSig; renderGains(data); }

  const pSig = JSON.stringify([APP && APP.preset_mbps, APP && APP.render_speed, b.quality_preset, b.target_minutes, data.totals.selected_seconds, data.totals.clips, data.files.map((f) => [f.status, f.fps, f.width, f.height]), !!$('#f-presets')]);
  if (force || pSig !== bsSigs.presets) { bsSigs.presets = pSig; if ($('#f-presets')) renderPresets(); }

  const sSig = JSON.stringify([b.status, b.target_minutes, b.stage, Math.round(b.progress || 0), data.has_key, data.files.map((f) => [f.id, f.name, f.status, f.rating_error, f.mode]), data.scenes.map((s) => [s.id, s.score, s.keep, s.type, s.title, s.summary, s.duration, s.start_sec, s.idx]), data.totals]);
  if (force || sSig !== bsSigs.scenes) { bsSigs.scenes = sSig; renderScenes(data); }

  const fabWrap = $('#render-fab-wrap');
  if (fabWrap) fabWrap.classList.remove('hidden');
  const aSig = JSON.stringify([b.status, Math.round(b.progress), b.stage, b.stage_detail, b.error, data.can_render, data.can_analyze, data.analyze_block_reason, data.totals.clips, data.totals.selected_minutes, b.target_minutes, b.quality_preset, !!data.output, APP && APP.preset_mbps, APP && APP.render_speed, data.files.map((f) => [f.status, f.fps, f.width, f.height, f.audio_tracks, f.roles])]);
  if (force || aSig !== bsSigs.action) { bsSigs.action = aSig; renderFab(data); }

  const rSig = JSON.stringify([data.output, b.status, b.upload_url, b.uploaded_at, b.archived_at, b.freed_bytes, data.files.map((f) => [f.id, f.name, f.size])]);
  if (force || rSig !== bsSigs.result) { bsSigs.result = rSig; renderResult(data); }

  let evSig = JSON.stringify(data.events);
  if (LANG === 'en') evSig += 'en';
  if (force || evSig !== bsSigs.events) { bsSigs.events = evSig; renderEvents(data); }
  updateScrollBottom();
}

// files

let filesDragId = null;

async function saveFileOrder(order) {
  try {
    const st = await api('POST', `/api/batches/${route.id}/files/order`, { order });
    if (st) applyBatchState(st, false);
  } catch (e) { toast(e.message, 'error'); }
}

function clearFileDropMarks(el) {
  $$('.file-row', el).forEach((r) => r.classList.remove('dragging', 'drop-before', 'drop-after'));
}

function wireFileDnD(el, ids) {
  const rows = $$('.file-row', el);
  let dragId = null;
  rows.forEach((row) => {
    const fid = parseInt(row.dataset.fid, 10);
    const grip = $('.file-grip', row);
    if (!grip) return;
    grip.addEventListener('dragstart', (e) => {
      dragId = fid;
      filesDragId = fid;
      e.dataTransfer.effectAllowed = 'move';
      e.dataTransfer.setData('text/plain', String(fid));
      try { e.dataTransfer.setDragImage(row, 16, 16); } catch (err) { /* ignore */ }
      row.classList.add('dragging');
    });
    grip.addEventListener('dragend', () => {
      dragId = null;
      filesDragId = null;
      clearFileDropMarks(el);
    });
    row.addEventListener('dragover', (e) => {
      if (dragId == null) return;
      e.preventDefault();
      e.dataTransfer.dropEffect = 'move';
      if (fid === dragId) return;
      const rect = row.getBoundingClientRect();
      const after = e.clientY > rect.top + rect.height / 2;
      rows.forEach((r) => r.classList.remove('drop-before', 'drop-after'));
      row.classList.add(after ? 'drop-after' : 'drop-before');
    });
    row.addEventListener('drop', (e) => {
      if (dragId == null) return;
      e.preventDefault();
      const movedId = dragId;
      const after = row.classList.contains('drop-after');
      const next = ids.filter((x) => x !== movedId);
      const ti = next.indexOf(fid);
      dragId = null;
      filesDragId = null;
      clearFileDropMarks(el);
      if (ti < 0) return;
      next.splice(after ? ti + 1 : ti, 0, movedId);
      if (next.join(',') !== ids.join(',')) saveFileOrder(next);
    });
  });
}

function renderFiles(d) {
  const el = $('#files-list');
  const cnt = $('#files-count');
  if (cnt) cnt.textContent = d.files.length ? String(d.files.length) : '';
  const reverseBtn = $('#btn-reverse-files');
  if (reverseBtn) reverseBtn.classList.toggle('hidden', d.files.length < 2 || ['rendering', 'archived'].includes(d.batch.status));
  if (!d.files.length) {
    el.innerHTML = `<div class="files-empty">${ic('upload')}<span>${t('files.empty')}</span></div>`;
    return;
  }
  const orderable = d.files.length > 1 && !['rendering', 'archived'].includes(d.batch.status);
  const ids = d.files.map((f) => f.id);
  el.innerHTML = d.files.map((f, idx) => {
    const color = FILE_STATUS[f.status] || 'muted';
    const removable = ['draft', 'review', 'analyzing'].includes(d.batch.status);
    const meta = [];
    if (f.duration) meta.push(fmtDur(f.duration));
    if (f.size) meta.push(fmtSize(f.size));
    if (f.audio_tracks > 1) meta.push(t('files.modeN', { n: f.audio_tracks }));
    else if (f.audio_tracks === 1) meta.push(t('files.mode1'));
    if (f.width) meta.push(`${f.width}×${f.height}`);
    if (f.fps) meta.push(`${Math.round(f.fps)} fps`);
    const tracks = Array.isArray(f.tracks) ? f.tracks : [];
    const roles = Array.isArray(f.roles) ? f.roles : [];
    const locked = ['rendering', 'archived'].includes(d.batch.status) || d.batch.stage === 'select'
      || ['pending', 'analyzing'].includes(f.status);
    const trackRows = tracks.length ? `<div class="file-tracks">${tracks.map((tk, i) => {
      const role = roles[i] || 'ignore';
      const mt = trackMetaText(tk);
      const roleId = `track-role-${f.id}-${i}`;
      return `<div class="track-row ${role === 'ignore' ? 'is-ignore' : ''}">
        <span class="track-num">${i + 1}</span>
        <span class="track-main"><span class="track-name">${esc(t('files.track', { n: i + 1 }))}</span>${mt ? `<span class="track-meta">${esc(mt)}</span>` : ''}</span>
        ${ddButton(roleId, `data-role-fid="${f.id}" data-role-idx="${i}" data-tip="${esc(t('tip.role'))}"${locked ? ' disabled' : ''}`)}
      </div>`;
    }).join('')}</div>` : '';
    const noAudio = !tracks.length;
    const noVoice = tracks.length > 0 && !roles.includes('voice');
    const warn = noAudio
      ? `<div class="f-warn">${ic('alert', 14)}<span class="flex1">${esc(t('files.noAudio'))}</span></div>`
      : noVoice ? `<div class="f-warn">${ic('alert', 14)}<span class="flex1">${esc(t('files.noVoice'))}</span></div>` : '';
    let status = '';
    if (f.status === 'analyzing') {
      status = `<div class="f-progress"><div class="bar"><div class="fill" style="transform:scaleX(${(f.progress || 0) / 100})"></div></div>
        <span class="stage">${esc(t('stage.' + f.stage) === 'stage.' + f.stage ? f.stage : t('stage.' + f.stage))} · ${Math.round(f.progress || 0)}%</span></div>`;
    } else if (f.status === 'error') {
      status = `<div class="f-error">${ic('alert', 14)}<span class="flex1">${esc(f.error || '')}</span><button class="btn sm" data-retry="${f.id}">${t('common.retry')}</button></div>`;
    } else if (f.status === 'cancelled') {
      status = `<div class="f-error" style="color:var(--muted)">${ic('x', 14)}<span class="flex1">${esc(t('files.cancelled'))}</span><button class="btn sm" data-retry="${f.id}">${t('common.retry')}</button></div>`;
    }
    const reorder = orderable
      ? `<span class="file-grip" draggable="true" role="button" aria-label="${esc(t('files.drag'))}" data-tip="${esc(t('tip.fileDrag'))}">${ic('grip', 15)}</span>`
      : '';
    const moveBtns = orderable
      ? `<button type="button" class="icon-btn file-move" data-mv="${f.id}" data-dir="-1" data-tip="${esc(t('tip.fileUp'))}" data-tip-head="${esc(t('files.up'))}" ${idx === 0 ? 'disabled' : ''}>${ic('chevronUp', 15)}</button>
         <button type="button" class="icon-btn file-move" data-mv="${f.id}" data-dir="1" data-tip="${esc(t('tip.fileDown'))}" data-tip-head="${esc(t('files.down'))}" ${idx === d.files.length - 1 ? 'disabled' : ''}>${ic('chevronDown', 15)}</button>`
      : '';
    return `<div class="file-row" data-fid="${f.id}">
      ${reorder}
      <span class="file-icon">${ic('film')}</span>
      <div class="flex1">
        <div class="file-top">
          <span class="file-name flex1" data-tip="${esc(f.path)}" data-tip-head="${esc(f.name)}">${esc(f.name)}</span>
          <span class="status ${color}"><span class="dot"></span>${t('fstatus.' + f.status)}</span>
          ${moveBtns}
          ${f.status === 'ready' ? `<button class="icon-btn" data-reanalyze="${f.id}" data-tip="${esc(t('tip.reanalyze'))}" data-tip-head="${esc(t('files.reanalyze'))}">${ic('rotateCw')}</button>` : ''}
          ${removable ? `<button class="icon-btn" data-rm="${f.id}" data-tip="${esc(t('files.rm'))}">${ic('x')}</button>` : ''}
        </div>
        <div class="file-meta">${esc(meta.join(' · '))}</div>
        ${trackRows}
        ${warn}
        ${status}
      </div>
    </div>`;
  }).join('');
  const roleItems = ['voice', 'app', 'ignore'].map((r) => ({ value: r, label: t('role.' + r) }));
  $$('[data-role-fid]', el).forEach((btn) => {
    const fid = parseInt(btn.dataset.roleFid, 10);
    const idx = parseInt(btn.dataset.roleIdx, 10);
    const f = d.files.find((x) => x.id === fid);
    const cur = ((f && f.roles) || [])[idx] || 'ignore';
    ddSet(btn.id, {
      items: roleItems,
      value: cur,
      onChange: (v) => changeTrackRole(fid, idx, v),
    });
    ddBind(btn.id);
  });
  $$('[data-retry]', el).forEach((btn) => {
    btn.onclick = async () => {
      try { const st = await api('POST', `/api/batches/${route.id}/files/${btn.dataset.retry}/retry`); applyBatchState(st, false); }
      catch (e) { toast(e.message, 'error'); }
    };
  });
  $$('[data-reanalyze]', el).forEach((btn) => {
    btn.onclick = async () => {
      try { const st = await api('POST', `/api/batches/${route.id}/files/${btn.dataset.reanalyze}/retry`); applyBatchState(st, false); }
      catch (e) { toast(e.message, 'error'); }
    };
  });
  $$('[data-rm]', el).forEach((btn) => {
    btn.onclick = async () => {
      try { const st = await api('DELETE', `/api/batches/${route.id}/files/${btn.dataset.rm}`); applyBatchState(st, false); }
      catch (e) { toast(e.message, 'error'); }
    };
  });
  if (orderable) {
    $$('[data-mv]', el).forEach((btn) => {
      btn.onclick = () => {
        const i = ids.indexOf(parseInt(btn.dataset.mv, 10));
        const j = i + parseInt(btn.dataset.dir, 10);
        if (i < 0 || j < 0 || j >= ids.length) return;
        const next = ids.slice();
        next[i] = ids[j];
        next[j] = ids[i];
        saveFileOrder(next);
      };
    });
    wireFileDnD(el, ids);
  }
}

// scenes

function scoreMeta(s) {
  if (s.score == null) return '-';
  let txt = String(Math.round(s.score));
  if (s.score_llm != null && Math.abs(Number(s.score) - Number(s.score_llm)) >= 0.05) txt += ` (LLM ${s.score_llm})`;
  return txt;
}

function renderScenes(d) {
  const el = $('#scenes-body');
  const ready = d.files.filter((f) => f.status === 'ready');
  if (!ready.length) {
    el.innerHTML = `<div class="muted sm" style="padding:6px 2px">${d.files.length ? t('sc.wait') : t('files.empty')}</div>`;
    return;
  }
  const t2 = d.totals;
  const busy = d.batch.status !== 'rendering' && d.batch.stage === 'select';
  const busyPct = Math.max(0, Math.min(100, Math.round(d.batch.progress || 0)));
  const byFile = {};
  d.scenes.forEach((s) => { (byFile[s.file_id] = byFile[s.file_id] || []).push(s); });
  const maxDur = Math.max(1, ...d.scenes.map((s) => s.duration || 0));

  let html = `<div class="scenes-bar">
    <div class="group">
      <button class="btn sm" data-act="autoselect" data-tip="${esc(t('tip.scAuto'))}" ${busy ? 'disabled' : ''}>${t('sc.auto')}</button>
      <button class="btn ghost sm" data-act="rate-unscored" data-tip="${esc(t('tip.scRateUnscored'))}">${ic('check', 14)}${t('sc.rateUnscored')}</button>
      <button class="btn ghost sm" data-act="all-on" data-tip="${esc(t('tip.scAll'))}" ${busy ? 'disabled' : ''}>${t('sc.keepAll')}</button>
      <button class="btn ghost sm" data-act="all-off" data-tip="${esc(t('tip.scNone'))}" ${busy ? 'disabled' : ''}>${t('sc.clear')}</button>
    </div>
    <div class="totals">${busy ? `<span class="sel-inline">${esc(t('stage.select'))} ${busyPct}%</span><span class="sep">·</span>` : ''}${t('sc.selected')} <b>${fmtMin(t2.selected_seconds)}</b> ${t('sc.of')} <b>${t2.target_minutes}</b> ${t('set.min')}<span class="sep">·</span>${t('sc.clips', { n: t2.clips })}</div>
  </div>`;

  for (const f of ready) {
    const scs = byFile[f.id] || [];
    const scored = scs.some((s) => s.score != null);
    const rateBtn = d.has_key
      ? `<button class="btn ghost sm" data-rate="${f.id}" data-tip="${esc(t('tip.scRate'))}">${ic('rotateCw', 14)}${scored ? t('sc.rerate') : t('sc.rate')}</button>`
      : `<span class="muted sm">${t('sc.noKey')}</span>`;
    html += `<div class="scene-group">
      <div class="sg-head">
        <div><span class="sg-name">${esc(f.name)}</span><span class="sg-meta">${t('sc.count', { n: scs.length })}${f.duration ? ' · ' + fmtDur(f.duration) : ''}</span></div>
        <div>${rateBtn}</div>
      </div>`;
    if (f.rating_error) {
      const msg = !d.has_key ? t('sc.noKeyHint') : f.rating_error;
      html += `<div class="note warn">${ic('alert')}<span>${esc(msg)}</span></div>`;
    }
    if (scs.length) {
      html += `<table class="scenes"><colgroup><col style="width:30px"><col style="width:24px"><col style="width:128px"><col style="width:76px"><col style="width:52px"><col style="width:84px"><col></colgroup>
        <thead><tr><th class="c-chk"></th><th></th><th>${t('col.time')}</th><th>${t('col.dur')}</th><th class="c-score" style="text-align:right">${t('col.score')}</th><th class="c-type">${t('col.type')}</th><th>${t('col.what')}</th></tr></thead><tbody>`;
      for (const s of scs) {
        let scoreCls = 'sc-none';
        if (s.score != null) scoreCls = s.score >= 7 ? 'sc-hi' : s.score >= 5 ? 'sc-mid' : 'sc-low';
        const scoreTxt = s.score != null ? Math.round(s.score) : '-';
        const barW = Math.max(6, Math.round(((s.duration || 0) / maxDur) * 100));
        const tcls = TYPE_CLASS[canonType(s.type)] || '';
        const typeHtml = s.type ? `<span class="type-badge ${tcls}">${esc(displayType(s.type))}</span>` : '';
        html += `<tr class="scene-row ${s.keep ? 'kept' : ''}" data-srow="${s.id}">
          <td class="c-chk"><input type="checkbox" data-scene="${s.id}" ${s.keep ? 'checked' : ''} ${busy ? 'disabled' : ''}></td>
          <td class="c-idx num">${s.idx + 1}</td>
          <td class="c-time">${fmtDur(s.start_sec)}–${fmtDur(s.end_sec)}</td>
          <td class="c-dur"><div class="dur-wrap"><span class="dur-num">${Math.round(s.duration)} ${LANG === 'en' ? 's' : 'с'}</span><span class="dur-bar"><i style="width:${barW}%"></i></span></div></td>
          <td class="c-score"><span class="score-badge ${scoreCls}">${scoreTxt}</span></td>
          <td class="c-type">${typeHtml}</td>
          <td class="c-title" data-tip-title="${esc(s.title || '')}" data-tip-text="${esc(s.summary || '')}" data-tip-hook="${esc(s.hook || '')}" data-tip-meta="${esc(fmtDur(s.start_sec) + '–' + fmtDur(s.end_sec) + ' · ' + scoreMeta(s) + ' · ' + displayType(s.type))}"><div class="sc-title">${esc(s.title || '-')}</div>${s.summary ? `<div class="sc-summary">${esc(s.summary)}</div>` : ''}</td>
        </tr>`;
      }
      html += `</tbody></table>`;
    } else {
      html += `<div class="muted sm" style="padding:6px 2px">${t('sc.wait')}</div>`;
    }
    html += `</div>`;
  }
  el.innerHTML = html;

  $$('[data-tip-title]', el).forEach((td) => {
    td.onmouseenter = () => showTip(td);
    td.onmouseleave = hideTip;
  });
  $$('input[data-scene]', el).forEach((cb) => {
    cb.onchange = async () => {
      try {
        const st = await api('PATCH', `/api/scenes/${cb.dataset.scene}`, { keep_user: cb.checked });
        applyBatchState(st, false);
      } catch (e) { toast(e.message, 'error'); }
    };
  });
  $$('[data-act]', el).forEach((btn) => { btn.onclick = () => sceneAction(btn.dataset.act); });
  $$('[data-rate]', el).forEach((btn) => {
    btn.onclick = async () => {
      try {
        const st = await api('POST', `/api/batches/${route.id}/rate`, { file_id: parseInt(btn.dataset.rate, 10), force: true });
        applyBatchState(st, false);
        toast(t('toast.rating'));
      } catch (e) { toast(e.message, 'error'); }
    };
  });
}

async function sceneAction(act) {
  try {
    let st;
    if (act === 'autoselect') st = await api('POST', `/api/batches/${route.id}/autoselect`);
    else if (act === 'all-on') st = await api('POST', `/api/batches/${route.id}/all`, { keep: true });
    else if (act === 'all-off') st = await api('POST', `/api/batches/${route.id}/all`, { keep: false });
    else if (act === 'rate-unscored') {
      const rows = (bs && bs.scenes) || [];
      if (!rows.some((s) => s.score == null)) return;
      st = await api('POST', `/api/batches/${route.id}/rate`, { unscored: true });
      applyBatchState(st, false);
      toast(t('toast.rating'));
      return;
    }
    if (st) applyBatchState(st, false);
  } catch (e) { toast(e.message, 'error'); }
}

// action

function blockReason(d) {
  const b = d.batch;
  if (b.status === 'rendering') return t('reason.rendering');
  if (b.status === 'archived') return t('reason.archived');
  if (b.stage === 'select') return t('reason.selecting');
  if (!d.files.length) return t('reason.noFiles');
  if (d.files.some((f) => f.status === 'pending' || f.status === 'analyzing')) return t('reason.analyzing');
  for (const f of d.files) {
    if (['configured', 'ready'].includes(f.status)) {
      if ((f.audio_tracks || 0) < 1) return t('reason.noAudio', { name: f.name });
      if (!(f.roles || []).includes('voice')) return t('reason.noVoice', { name: f.name });
    }
  }
  if (d.files.some((f) => f.status === 'configured')) return t('reason.pendingConfigured');
  if (!d.files.some((f) => f.status === 'ready')) return t('reason.noReady');
  if (!d.totals.clips) return t('reason.noScenes');
  return '';
}

function renderFab(d) {
  const wrap = $('#render-fab-wrap');
  const btn = $('#render-fab');
  const folderBtn = $('#render-folder');
  const pop = $('#render-pop');
  if (!wrap || !btn || !pop) return;
  const b = d.batch;
  const rendering = b.status === 'rendering';
  const analyzing = b.status === 'analyzing' || (b.status !== 'rendering' && b.stage === 'select');
  const hasOutput = !!d.output;
  if (folderBtn) {
    folderBtn.classList.toggle('hidden', !hasOutput);
    folderBtn.onclick = async (e) => {
      e.stopPropagation();
      try { await api('POST', `/api/batches/${route.id}/open-folder`); } catch (err) { toast(err.message, 'error'); }
    };
  }
  const reason = blockReason(d);
  const presetKey = 'set.p.' + b.quality_preset;
  let popHtml = '';
  if (rendering) {
    const stageLabel = t('stage.' + b.stage) === 'stage.' + b.stage ? t('stage.render') : t('stage.' + b.stage);
    popHtml = `<div class="fab-pop-title"><span>${esc(stageLabel)}</span><span class="pct">${Math.round(b.progress || 0)}%</span></div>
      <div class="bar big"><div class="fill" style="transform:scaleX(${(b.progress || 0) / 100})"></div></div>
      <div class="fab-pop-row"><span class="muted sm" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${LANG === 'ru' ? esc(b.stage_detail || '') : ''}</span></div>
      <button class="btn ghost sm fab-cancel" id="fab-cancel" data-tip="${esc(t('tip.cancelRender'))}">${t('act.cancel')}</button>`;
  } else {
    const presetName = t(presetKey);
    const cq = (APP && APP.quality_presets && APP.quality_presets[b.quality_preset]) ? APP.quality_presets[b.quality_preset].cq : '';
    const est = estimatePreset(b.quality_preset, d);
    const estTxt = est ? t('set.est', { size: est.size, time: est.time }) : '';
    popHtml = `<div class="fab-pop-row"><span class="muted">${t('fab.clips')}</span><b>${d.totals.clips}</b></div>
      <div class="fab-pop-row"><span class="muted">${t('fab.minutes')}</span><b>${fmtMin(d.totals.selected_seconds)} / ${d.totals.target_minutes} ${t('set.min')}</b></div>
      <div class="fab-pop-row"><span class="muted">${t('fab.quality')}</span><b>${esc(presetName)}${cq !== '' ? ' · CQ ' + cq : ''}</b></div>
      ${estTxt ? `<div class="fab-pop-row"><span class="muted">${t('fab.estimate')}</span><b>${esc(estTxt)}</b></div>` : ''}
      ${reason ? `<div class="fab-pop-reason">${esc(reason)}</div>` : ''}
      ${analyzing ? `<button class="btn ghost sm fab-cancel" id="fab-cancel" data-tip="${esc(t('tip.cancelAnalysis'))}">${t('act.cancelAnalysis')}</button>` : ''}`;
  }
  pop.innerHTML = popHtml;
  if (rendering) {
    btn.innerHTML = `${ic('film', 15)}${t('fab.rendering')} ${Math.round(b.progress || 0)}%`;
    btn.classList.add('busy');
    btn.disabled = false;
  } else {
    btn.classList.remove('busy');
    btn.innerHTML = `${ic('film', 15)}${hasOutput ? t('act.rebuild') : t('act.render')}`;
    btn.disabled = !d.can_render;
  }
  btn.onclick = async (e) => {
    e.stopPropagation();
    if (rendering || !d.can_render) return;
    if (hasOutput) {
      const ok = await confirmModal(t('rebuild.title'), t('rebuild.text'));
      if (!ok) return;
    }
    try { const st = await api('POST', `/api/batches/${route.id}/render`); applyBatchState(st, false); }
    catch (err) { toast(err.message, 'error'); }
  };
  const cancelBtn = $('#fab-cancel', pop);
  if (cancelBtn) cancelBtn.onclick = (e) => {
    e.stopPropagation();
    cancelBatchWork();
  };
}

async function cancelBatchWork() {
  try {
    const st = await api('POST', `/api/batches/${route.id}/cancel`);
    applyBatchState(st, false);
  } catch (err) { toast(err.message, 'error'); }
}

// result

function renderResult(d) {
  const sec = $('#sec-result');
  const el = $('#result-body');
  if (!d.output) { sec.classList.add('hidden'); el.innerHTML = ''; return; }
  sec.classList.remove('hidden');
  const o = d.output, b = d.batch;
  let html = '';
  if (o.stale) html += `<div class="note warn">${ic('alert')}<span>${t('res.stale')}</span></div>`;
  html += `<div class="res-row">
    <span class="res-icon">${ic('film', 17)}</span>
    <div class="res-main">
      <div class="res-path" data-tip="${esc(o.video)}">${esc(o.video)}</div>
      <div class="res-meta">${[fmtDur(o.duration), fmtSize(o.size), fmtTime(o.mtime)].filter(Boolean).join(' · ')}</div>
    </div>
  </div>`;

  html += `<div class="res-actions">`;
  if (b.status === 'done') {
    html += `<button class="btn primary" id="btn-uploaded" data-tip="${esc(t('tip.uploaded'))}">${ic('check', 15)}${t('res.uploadedBtn')}</button>`;
  } else if (b.status === 'uploaded') {
    html += `<span class="status green"><span class="dot"></span>${t('res.uploadedAt', { when: fmtTime(b.uploaded_at) })}</span>${b.upload_url ? ` · <a href="${esc(b.upload_url)}" target="_blank" rel="noreferrer">${t('res.link')}</a>` : ''}`;
  }
  if (o.chapters && o.chapters.ok && o.chapters.text) {
    html += `<button class="btn sm" id="btn-copy-chapters" data-tip="${esc(t('tip.copyChapters'))}">${ic('copy', 14)}${t('res.copyChapters')}</button>`;
    html += `<button class="btn sm" id="btn-save-chapters" data-tip="${esc(t('tip.saveChapters'))}">${ic('download', 14)}${t('res.saveChapters')}</button>`;
  }
  html += `<button class="btn sm" id="btn-to-editor" data-tip="${esc(t('tip.toEditor'))}">${ic('scissors', 14)}${t('res.toEditor')}</button>`;
  html += `<button class="btn sm" id="btn-open-folder" data-tip="${esc(t('tip.openFolder'))}">${ic('folder', 14)}${t('res.openFolder')}</button>`;
  html += `</div>`;

  if (b.status === 'archived') {
    html += `<div class="note ok">${ic('checkBtn')}<span>${t('res.archived', { size: fmtSize(b.freed_bytes || 0) })}</span></div>`;
  } else if (b.status === 'done' || b.status === 'uploaded') {
    const total = d.files.reduce((a, f) => a + (f.size || 0), 0);
    html += `<div class="res-note">
      <div class="rn-text">${t('res.sourcesN', { n: d.files.length, size: fmtSize(total) })}${b.status === 'done' ? `<span class="muted">${t('res.notUploaded')}</span>` : ''}</div>
      <button class="btn danger sm" id="btn-cleanup" data-tip="${esc(t('tip.cleanup'))}">${ic('trash', 14)}${t('res.cleanup')}</button>
    </div>`;
  }
  el.innerHTML = html;

  const openBtn = $('#btn-open-folder', el);
  if (openBtn) openBtn.onclick = async () => {
    try { await api('POST', `/api/batches/${route.id}/open-folder`); } catch (e) { toast(e.message, 'error'); }
  };
  const edBtn = $('#btn-to-editor', el);
  if (edBtn) edBtn.onclick = () => { location.hash = '#/editor/' + route.id; };
  const copyChBtn = $('#btn-copy-chapters', el);
  if (copyChBtn) copyChBtn.onclick = async () => {
    const txt = (o.chapters && o.chapters.text) || '';
    if (!txt) return;
    try { await navigator.clipboard.writeText(txt); toast(t('toast.copied')); }
    catch (err) {
      const ta = document.createElement('textarea');
      ta.value = txt; ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); toast(t('toast.copied')); } catch (err2) { toast(t('common.retry'), 'error'); }
      ta.remove();
    }
  };
  const saveChBtn = $('#btn-save-chapters', el);
  if (saveChBtn) saveChBtn.onclick = async () => {
    try {
      const res = await api('POST', `/api/batches/${route.id}/chapters/save`, {});
      toast(t('toast.chaptersSaved', { path: res.path || '' }), 'ok');
    } catch (err) { toast(err.message, 'error'); }
  };
  const upBtn = $('#btn-uploaded', el);
  if (upBtn) upBtn.onclick = async () => {
    try { const st = await api('POST', `/api/batches/${route.id}/uploaded`, {}); applyBatchState(st, false); toast(t('toast.uploaded')); }
    catch (e) { toast(e.message, 'error'); }
  };
  const clBtn = $('#btn-cleanup', el);
  if (clBtn) clBtn.onclick = openCleanupModal;
}

function openCleanupModal() {
  const files = bs.files;
  const total = files.reduce((a, f) => a + (f.size || 0), 0);
  const clipsBytes = (bs.output && bs.output.clips_bytes) || 0;
  const list = files.map((f) => `<li><span>${esc(f.name)}</span><span class="muted">${fmtSize(f.size)}</span></li>`).join('');
  const warn = bs.batch.status === 'done' ? t('cl.warnDone') : '';
  const clipsHtml = clipsBytes > 0
    ? `<div class="cl-clips">
        <div class="muted sm">${t('cl.clipsHelp', { size: fmtSize(clipsBytes) })}</div>
        <label class="cl-check"><input type="checkbox" id="cl-drop-clips"><span>${t('cl.dropClips', { size: fmtSize(clipsBytes) })}</span></label>
        <div class="muted sm">${t('cl.dropClipsHint')}</div>
      </div>`
    : '';
  openModal(t('cl.title'), `
    <div class="note warn" style="margin-top:0">${ic('alert')}<span>${warn}${t('cl.text')}</span></div>
    <ul class="m-list">${list}</ul>
    <div class="muted sm">${t('cl.total', { size: fmtSize(total) })}</div>
    ${clipsHtml}
    <div class="modal-actions"><button class="btn" data-close>${t('cl.leave')}</button><button class="btn danger" id="cl-confirm">${ic('trash', 14)}${t('cl.toBin')}</button></div>`,
    (modal, close) => {
      modal.querySelector('#cl-confirm').onclick = async () => {
        const drop = modal.querySelector('#cl-drop-clips');
        const dropClips = !!(drop && drop.checked);
        close();
        try {
          const st = await api('POST', `/api/batches/${route.id}/cleanup`, { confirm: true, drop_clips: dropClips });
          applyBatchState(st, false);
          toast(t('toast.cleaned'), 'ok');
        } catch (e) { toast(e.message, 'error'); pollBatch(); }
      };
    });
}

// events

function renderEvents(d) {
  const el = $('#events-body');
  if (!el) return;
  if (!d.events.length) { el.innerHTML = `<div class="muted sm">${t('ev.empty')}</div>`; return; }
  el.innerHTML = d.events.map((e) => `<div class="event ${esc(e.level)}"><span class="ev-time">${fmtTime(e.ts)}</span><span>${esc(e.message)}</span></div>`).join('');
}

// console (application log)

const CON = { open: false, last: 0, lines: [], loading: false, load: null };

function bindConsole() {
  CON.open = false; CON.last = 0; CON.lines = []; CON.loading = false;
  const det = $('#con-details');
  const logEl = $('#con-log');
  if (!det || !logEl) return;
  const err = $('#con-err');
  const renderCon = () => {
    if (!logEl || !document.body.contains(logEl)) return;
    const nearBottom = logEl.scrollHeight - logEl.scrollTop - logEl.clientHeight < 40;
    if (!CON.lines.length) logEl.innerHTML = `<div class="muted sm">${t('con.empty')}</div>`;
    else logEl.innerHTML = CON.lines.map((r) => `<div class="con-line ${esc(r.level)}"><span class="ev-time">${fmtClock(r.ts)}</span><span class="con-text">${esc(r.text)}</span></div>`).join('');
    if (nearBottom) logEl.scrollTop = logEl.scrollHeight;
  };
  const load = async (reset) => {
    if (CON.loading) return;
    CON.loading = true;
    try {
      const after = reset ? 0 : CON.last;
      const data = await api('GET', `/api/logs?after=${after}&limit=400&errors=${err && err.checked ? 1 : 0}`);
      if (!document.body.contains(logEl)) return;
      if (reset) { CON.lines = []; CON.last = 0; }
      const lines = data.lines || [];
      if (lines.length) {
        CON.lines = CON.lines.concat(lines).slice(-600);
        CON.last = Math.max(CON.last, lines[lines.length - 1].id || 0);
        if (lines.length < 400) CON.last = Math.max(CON.last, data.last || 0);
      } else {
        CON.last = Math.max(CON.last, data.last || 0);
      }
      renderCon();
    } catch (e) { /* ignore */ }
    finally { CON.loading = false; }
  };
  CON.load = load;
  det.addEventListener('toggle', () => {
    CON.open = det.open;
    if (CON.open) {
      logEl.innerHTML = `<div class="muted sm">${t('con.loading')}</div>`;
      load(true);
    }
  });
  if (err) err.onchange = () => { if (CON.open) load(true); };
  const copyBtn = $('#con-copy');
  if (copyBtn) copyBtn.onclick = async (e) => {
    e.preventDefault();
    const txt = CON.lines.map((r) => `${fmtClock(r.ts)} ${String(r.level).toUpperCase()} ${r.text}`).join('\n');
    try { await navigator.clipboard.writeText(txt); toast(t('toast.copied')); }
    catch (err2) {
      const ta = document.createElement('textarea');
      ta.value = txt; ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); toast(t('toast.copied')); } catch (e3) { toast(t('common.retry'), 'error'); }
      ta.remove();
    }
  };
  const openBtn = $('#con-open');
  if (openBtn) openBtn.onclick = async (e) => {
    e.preventDefault();
    try { await api('POST', '/api/logs/open'); } catch (err2) { toast(err2.message, 'error'); }
  };
}

async function pollConsole() {
  if (!CON.open || !CON.load || CON.loading) return;
  await CON.load(false);
}

// ---------- settings page ----------

let MODELS_STATE = { provider: null, list: [], loading: false, error: null };

function layoutCardHtml(id) {
  const prev = {
    stack: '<i class="p2"></i><i class="p3"></i>',
    console: '<i class="p1"></i><i class="p5"></i>',
    film: '<i style="left:8px;right:8px;top:8px;height:10px"></i><i style="left:8px;right:8px;top:24px;height:16px"></i>',
  }[id];
  return `<button type="button" class="layout-card ${document.documentElement.dataset.layout === id ? 'active' : ''}" data-layout="${id}">
    <div class="lc-prev">${prev}</div>
    <div class="lc-name">${t('layout.' + id)}</div>
    <div class="lc-desc">${t('layout.' + id + '.desc')}</div>
  </button>`;
}

async function renderSettings() {
  let s;
  try { s = await api('GET', '/api/settings'); } catch (e) { mount(`<div class="page"><div class="note err">${ic('alert')}<span>${esc(e.message)}</span></div></div>`); return; }
  APP = s;
  if (MODELS_STATE.provider !== s.llm_provider) MODELS_STATE = { provider: s.llm_provider, list: [], loading: false, error: null };
  const keySet = (s.provider_keys || {})[s.llm_provider];
  const providerMeta = (s.providers || {})[s.llm_provider] || {};
  const keyRequired = providerMeta.key_required !== false;
  const whis = ['large-v3-turbo', 'medium'];
  if (s.whisper_model && !whis.includes(s.whisper_model)) whis.push(s.whisper_model);

  mount(`<div class="page view">
    <div class="page-head"><h1 class="page-title">${t('set2.title')}</h1></div>

    <section class="panel">
      <div class="panel-head"><h2 class="panel-title">${t('ds.title')}</h2></div>
      <div class="form-grid">
        <div class="field"><span class="field-label" data-tip="${esc(t('tip.provider'))}">${t('ds.provider')}</span>${ddButton('s-provider')}</div>
        <div class="field"><span class="field-label" data-tip="${esc(t('tip.baseUrl'))}">${t('ds.baseUrl')}</span><input id="s-base" type="text" value="${esc(s.llm_base_url || '')}" autocomplete="off" spellcheck="false"></div>
        <label class="field"><span class="field-label" data-tip="${esc(t('tip.key'))}">${t('ds.key')}</span>
          <input id="s-key" type="password" autocomplete="off" placeholder="${keySet ? t('ds.keySet') : (keyRequired ? t('ds.keyEmpty') : t('ds.keyOptional'))}"></label>
        <div class="field"><span class="field-label" data-tip="${esc(t('tip.model'))}">${t('ds.model')}</span>
          <div style="display:flex;gap:6px;align-items:center"><div id="s-model-box" class="flex1"></div><button class="icon-btn" id="s-refresh" data-tip="${esc(t('ds.refresh'))}">${ic('rotateCw', 15)}</button></div>
          <span class="inline-status" id="s-models-status"></span>
        </div>
      </div>
      <div class="row-actions">
        <button class="btn primary" id="s-save">${t('common.save')}</button>
        <button class="btn" id="s-test">${t('ds.test')}</button>
        <span id="s-test-res" class="inline-status"></span>
      </div>
      <div class="info-line">${t('ds.hint')}</div>
    </section>

    <section class="panel">
      <div class="panel-head"><h2 class="panel-title">${t('sp.title')}</h2></div>
      <div class="form-grid">
        <div class="field"><span class="field-label" data-tip="${esc(t('tip.whisperModel'))}">${t('sp.model')}</span>
          <div class="seg" id="s-whisper">${whis.map((m) => `<button type="button" data-whisper="${esc(m)}" class="${m === s.whisper_model ? 'active' : ''}">${esc(m)}</button>`).join('')}</div></div>
        <div class="field"><span class="field-label" data-tip="${esc(t('tip.tlang'))}">${t('sp.lang')}</span>${ddButton('s-tlang')}</div>
      </div>
      <div class="info-line">${t('sp.hint')}</div>
    </section>

    <section class="panel">
      <div class="panel-head"><h2 class="panel-title">${t('ui.title')}</h2></div>
      <div class="form-grid">
        <div class="field"><span class="field-label" data-tip="${esc(t('tip.theme'))}">${t('ui.theme')}</span>${ddButton('s-theme')}</div>
        <div class="field"><span class="field-label" data-tip="${esc(t('tip.scale'))}">${t('ui.scale')}</span>
          <div class="seg" id="s-scale">${SCALES.map((v) => `<button type="button" data-scale="${v}" class="${Math.abs((Number(s.ui_scale) || 1) - v) < 0.01 ? 'active' : ''}">${Math.round(v * 100)}%</button>`).join('')}</div></div>
        <div class="field full"><span class="field-label" data-tip="${esc(t('tip.layout'))}">${t('ui.layout')}</span><div class="layout-cards" id="s-layout">${LAYOUTS.map(layoutCardHtml).join('')}</div></div>
      </div>
    </section>

    <section class="panel">
      <div class="panel-head"><h2 class="panel-title">${t('beh.title')}</h2></div>
      <div class="toggle-row"><div><div class="tr-label">${t('beh.tray')}</div><div class="tr-desc">${t('beh.trayDesc')}</div></div>
        <label class="switch"><input type="checkbox" id="s-tray" ${s.close_to_tray ? 'checked' : ''}><span class="sw-track"></span></label></div>
      <div class="toggle-row"><div><div class="tr-label">${t('beh.notify')}</div><div class="tr-desc">${t('beh.notifyDesc')}</div></div>
        <label class="switch"><input type="checkbox" id="s-notify" ${s.notifications ? 'checked' : ''}><span class="sw-track"></span></label></div>
    </section>

    <section class="panel">
      <div class="panel-head"><h2 class="panel-title">${t('out.title')}</h2></div>
      <label class="field"><span class="field-label" data-tip="${esc(t('tip.outdir'))}">${t('out.label')}</span>
        <input id="s-outdir" type="text" value="${esc(s.output_dir || '')}" placeholder="${t('out.ph')}"></label>
      <div class="info-line">ffmpeg: ${esc(s.ffmpeg || '-')} · ffprobe: ${esc(s.ffprobe || '-')}</div>
    </section>

    <section class="panel">
      <div class="panel-head"><h2 class="panel-title">${t('cache.title')}</h2><span class="muted sm" id="cache-size"></span></div>
      <div class="info-line" style="margin-top:0;margin-bottom:10px;word-break:normal">${t('cache.desc')}</div>
      <button class="btn danger sm" id="cache-clear" data-tip="${esc(t('tip.cache'))}">${ic('trash', 14)}${t('cache.clear')}</button>
    </section>

    <div class="row-actions" style="margin-top:4px"><button class="btn ghost" id="btn-dev">${ic('wrench', 15)}${t('dev.open')}</button></div>
  </div>`);

  const provItems = Object.entries(s.providers || {}).map(([id, meta]) => ({ value: id, label: meta.label }));
  ddSet('s-provider', {
    items: provItems,
    value: s.llm_provider,
    searchable: provItems.length > 6,
    onChange: async (v) => {
      try {
        APP = await api('PUT', '/api/settings', { llm_provider: v });
        $('#s-base').value = APP.llm_base_url || '';
        MODELS_STATE = { provider: v, list: [], loading: false, error: null };
        const kset = (APP.provider_keys || {})[v];
        const meta = (APP.providers || {})[v] || {};
        $('#s-key').value = '';
        $('#s-key').placeholder = kset ? t('ds.keySet') : (meta.key_required === false ? t('ds.keyOptional') : t('ds.keyEmpty'));
        $('#s-test-res').textContent = '';
        drawModelBox();
        if ($('#s-base').value.trim() && (kset || meta.key_required === false)) fetchModels();
      } catch (e) { toast(e.message, 'error'); }
    },
  });
  ddBind('s-provider');

  ddSet('s-theme', { items: themeItems(), value: s.theme, onChange: (v) => setTheme(v) });
  ddBind('s-theme');

  $('#s-base').onchange = async () => {
    try {
      APP = await api('PUT', '/api/settings', { llm_base_url: $('#s-base').value.trim() });
      const meta = (APP.providers || {})[APP.llm_provider] || {};
      if ($('#s-base').value.trim() && ($('#s-key').value.trim() || (APP.provider_keys || {})[APP.llm_provider] || meta.key_required === false)) fetchModels();
      toast(t('form.saved'));
    } catch (e) { toast(e.message, 'error'); }
  };

  $('#s-save').onclick = async () => {
    const key = $('#s-key').value.trim();
    const prov = DD['s-provider'].value;
    try {
      const patch = { llm_provider: prov, llm_base_url: $('#s-base').value.trim() };
      const modelInput = $('#s-model-input');
      if (modelInput && modelInput.value.trim()) patch.llm_model = modelInput.value.trim();
      if (key) patch.llm_api_key = key;
      APP = await api('PUT', '/api/settings', patch);
      toast(t('form.saved'));
      MODELS_STATE = { provider: prov, list: [], loading: false, error: null };
      await renderSettings();
    } catch (e) { toast(e.message, 'error'); }
  };

  $('#s-test').onclick = async () => {
    const resEl = $('#s-test-res');
    resEl.textContent = t('ds.testing');
    resEl.style.color = '';
    try {
      const body = { provider: DD['s-provider'].value, base_url: $('#s-base').value.trim(), model: APP.llm_model || '' };
      const key = $('#s-key').value.trim();
      if (key) body.key = key;
      const res = await api('POST', '/api/settings/test-llm', body);
      resEl.textContent = res.ok ? `${t('ds.ok')} · ${res.detail}` : t('ds.fail', { msg: res.detail });
      resEl.style.color = res.ok ? 'var(--ok)' : 'var(--danger)';
    } catch (e) {
      resEl.textContent = t('ds.fail', { msg: e.message });
      resEl.style.color = 'var(--danger)';
    }
  };

  $('#s-refresh').onclick = () => fetchModels(true);

  const curLang = (s.transcribe || {}).language || 'auto';
  const langItems = LANGS.map((c) => ({ value: c, label: t('lang.' + c) }));
  if (!LANGS.includes(curLang)) langItems.unshift({ value: curLang, label: curLang });
  ddSet('s-tlang', {
    items: langItems,
    value: curLang,
    onChange: async (v) => {
      try { APP = await api('PUT', '/api/settings', { transcribe: { language: v } }); toast(t('form.saved')); }
      catch (err) { toast(err.message, 'error'); }
    },
  });
  ddBind('s-tlang');

  $('#s-whisper').onclick = async (e) => {
    const btn = e.target.closest('button[data-whisper]');
    if (!btn || btn.classList.contains('active')) return;
    $$('#s-whisper button').forEach((b) => b.classList.toggle('active', b === btn));
    try { APP = await api('PUT', '/api/settings', { whisper_model: btn.dataset.whisper }); toast(t('form.saved')); }
    catch (err) { toast(err.message, 'error'); }
  };

  $('#s-scale').onclick = async (e) => {
    const btn = e.target.closest('button[data-scale]');
    if (!btn || btn.classList.contains('active')) return;
    $$('#s-scale button').forEach((b) => b.classList.toggle('active', b === btn));
    await setScale(parseFloat(btn.dataset.scale));
  };

  $('#s-layout').onclick = async (e) => {
    const card = e.target.closest('.layout-card');
    if (!card || card.classList.contains('active')) return;
    $$('#s-layout .layout-card').forEach((c) => c.classList.toggle('active', c === card));
    await setLayout(card.dataset.layout);
    toast(t('form.saved'));
  };

  $('#s-tray').onchange = async () => {
    try { APP = await api('PUT', '/api/settings', { close_to_tray: $('#s-tray').checked }); toast(t('form.saved')); }
    catch (e) { toast(e.message, 'error'); }
  };
  $('#s-notify').onchange = async () => {
    try { APP = await api('PUT', '/api/settings', { notifications: $('#s-notify').checked }); toast(t('form.saved')); }
    catch (e) { toast(e.message, 'error'); }
  };

  $('#s-outdir').onchange = async () => {
    try { APP = await api('PUT', '/api/settings', { output_dir: $('#s-outdir').value.trim() }); toast(t('form.saved')); }
    catch (e) { toast(e.message, 'error'); }
  };

  const loadCacheInfo = async () => {
    const sizeEl = $('#cache-size');
    if (!sizeEl) return;
    try {
      const info = await api('GET', '/api/cache/info');
      sizeEl.textContent = info.bytes ? t('cache.size', { size: fmtSize(info.bytes) }) : t('cache.empty');
      const btn = $('#cache-clear');
      if (btn) btn.disabled = !info.bytes;
    } catch (e) { /* ignore */ }
  };
  loadCacheInfo();
  $('#cache-clear').onclick = async () => {
    const ok = await confirmModal(t('cache.clearTitle'), t('cache.clearText'));
    if (!ok) return;
    try {
      await api('POST', '/api/cache/clear');
      toast(t('cache.cleared'), 'ok');
      loadCacheInfo();
    } catch (e) { toast(e.message, 'error'); }
  };

  $('#btn-dev').onclick = () => { location.hash = '#/dev'; };

  drawModelBox();
  if ($('#s-base').value.trim() && ((s.provider_keys || {})[s.llm_provider] || !keyRequired)) fetchModels();
  tutApplyKeyHighlight();
}

function drawModelBox() {
  const box = $('#s-model-box');
  const status = $('#s-models-status');
  if (!box) return;
  APP = APP || {};
  const prov = DD['s-provider'] ? DD['s-provider'].value : (APP.llm_provider || 'deepseek');
  const known = MODELS_STATE.provider === prov ? MODELS_STATE.list : [];
  const cur = APP.llm_model || '';
  if (MODELS_STATE.loading) {
    box.innerHTML = `<div class="dd-btn" style="opacity:.6;cursor:default"><span class="dd-val">${t('ds.loading')}</span></div>`;
    if (status) status.textContent = '';
    return;
  }
  if (known.length) {
    const items = known.map((m) => ({ value: m, label: m }));
    if (cur && !known.includes(cur)) items.unshift({ value: cur, label: cur, hint: '•' });
    const id = 's-model-dd';
    if (!$('#' + id)) box.innerHTML = ddButton(id);
    ddSet(id, {
      items,
      value: cur || known[0],
      searchable: items.length > 8,
      mono: true,
      onChange: async (v) => {
        try { APP = await api('PUT', '/api/settings', { llm_model: v }); toast(t('form.saved')); }
        catch (e) { toast(e.message, 'error'); }
      },
    });
    ddBind(id);
    if (!cur || !known.includes(cur)) {
      DD[id].value = known[0];
      ddRender(id);
      api('PUT', '/api/settings', { llm_model: known[0] }).then((s) => { APP = s; }).catch(() => {});
    }
    if (status) status.textContent = t('ds.loaded', { n: known.length });
  } else {
    box.innerHTML = `<input id="s-model-input" type="text" value="${esc(cur)}" placeholder="${t('ds.manualPh')}" autocomplete="off" spellcheck="false">`;
    const inp = $('#s-model-input');
    inp.onchange = async () => {
      try { APP = await api('PUT', '/api/settings', { llm_model: inp.value.trim() }); toast(t('form.saved')); }
      catch (e) { toast(e.message, 'error'); }
    };
    if (status) {
      const prov2 = DD['s-provider'] ? DD['s-provider'].value : prov;
      const typedKey = $('#s-key') ? $('#s-key').value.trim() : '';
      const hasKey = !!typedKey || !!((APP.provider_keys || {})[prov2]);
      const meta = (APP.providers || {})[prov2] || {};
      status.textContent = meta.key_required === false ? (APP.llm_base_url ? '' : t('ds.enterBase')) : (hasKey ? '' : t('ds.needKey'));
    }
  }
}

async function fetchModels(force = false) {
  const prov = DD['s-provider'] ? DD['s-provider'].value : (APP && APP.llm_provider) || 'deepseek';
  const base = $('#s-base') ? $('#s-base').value.trim() : '';
  const key = $('#s-key') ? $('#s-key').value.trim() : '';
  MODELS_STATE = { provider: prov, list: [], loading: true, error: null };
  drawModelBox();
  try {
    const body = { provider: prov, base_url: base };
    if (key) body.key = key;
    const res = await api('POST', '/api/llm/models', body);
    const list = (res && res.ok && Array.isArray(res.models)) ? res.models : [];
    MODELS_STATE = { provider: prov, list, loading: false, error: res.ok ? null : (res.error || 'error') };
    if (force && !res.ok) toast(t('ds.loadFail', { msg: res.error || 'error' }), 'warn');
  } catch (e) {
    MODELS_STATE = { provider: prov, list: [], loading: false, error: e.message };
  }
  drawModelBox();
  const status = $('#s-models-status');
  if (status && MODELS_STATE.error) status.textContent = t('ds.loadFail', { msg: MODELS_STATE.error });
}

// ---------- developer page ----------

function devRow(label, inner, tip = '') {
  return `<label class="field"><span class="field-label"${tip ? ` data-tip="${esc(t(tip))}"` : ''}>${label}</span>${inner}</label>`;
}

async function renderDev() {
  let s;
  try { s = await api('GET', '/api/settings'); } catch (e) { mount(`<div class="page"><div class="note err">${ic('alert')}<span>${esc(e.message)}</span></div></div>`); return; }
  APP = s;
  const promptVal = s.prompt_system && s.prompt_system.trim() ? s.prompt_system : (s.default_prompt || '');
  const isCustom = !!(s.prompt_system && s.prompt_system.trim());
  const r = s.rating || {}, tc = s.transcribe || {}, rd = s.render || {}, pr = s.presets || {}, sc = s.scene || {}, so = s.sound || {};
  const ft = s.features || {}, rr = s.rerank || {}, ht = s.hook_trim || {}, at = s.auto_target || {};
  const cq = pr.cq || {}, mb = pr.mbps || {};
  const wmodels = ['large-v3-turbo', 'medium'];
  if (s.whisper_model && !wmodels.includes(s.whisper_model)) wmodels.push(s.whisper_model);
  const nvencs = ['p4', 'p5', 'p6', 'p7'];
  const curNv = rd.nvenc_preset || 'p6';
  if (!nvencs.includes(curNv)) nvencs.push(curNv);

  mount(`<div class="page view">
    <div class="batch-head" style="margin-bottom:16px">
      <button class="btn ghost sm" id="btn-dev-back">${ic('chevronLeft')}${t('dev.back')}</button>
      <h1 class="page-title" style="margin-left:6px">${t('dev.title')}</h1>
    </div>

    <section class="panel">
      <div class="panel-head"><h2 class="panel-title" data-tip="${esc(t('tip.prompt'))}">${t('dev.prompt')} <span class="count" id="d-prompt-badge">${isCustom ? t('dev.promptCustom') : t('dev.promptVer', { v: s.prompt_version || 5 })}</span></h2>
        <button class="btn ghost sm" id="d-prompt-reset">${ic('rotateCw', 13)}${t('dev.promptReset')}</button></div>
      <div class="dev-section-desc">${t('dev.promptDesc')}</div>
      <textarea id="d-prompt" class="dev-prompt" spellcheck="false">${esc(promptVal)}</textarea>
    </section>

    <section class="panel">
      <div class="panel-head"><h2 class="panel-title">${t('dev.rating')}</h2></div>
      <div class="form-grid-3">
        ${devRow(t('dev.temp'), spin('d-temperature', r.temperature ?? 0.3, 'min="0" max="2" step="0.1"'), 'tip.temp')}
        ${devRow(t('dev.maxTokens'), spin('d-max_tokens', r.max_tokens ?? 12000, 'min="256" max="200000" step="256"'), 'tip.maxTokens')}
        ${devRow(t('dev.batchSize'), spin('d-batch_size', r.batch_size ?? 12, 'min="1" max="60" step="1"'), 'tip.batchSize')}
      </div>
    </section>

    <section class="panel">
      <div class="panel-head"><h2 class="panel-title">${t('dev.smart')}</h2></div>
      <div class="form-grid-3">
        <div class="field"><span class="field-label" data-tip="${esc(t('tip.featEnabled'))}">${t('dev.featEnabled')}</span><label class="switch"><input type="checkbox" id="d-feat-enabled" ${ft.enabled !== false ? 'checked' : ''}><span class="sw-track"></span></label></div>
        <div class="field"><span class="field-label" data-tip="${esc(t('tip.featMotion'))}">${t('dev.featMotion')}</span><label class="switch"><input type="checkbox" id="d-feat-motion" ${ft.motion ? 'checked' : ''}><span class="sw-track"></span></label></div>
        ${devRow(t('dev.featStrength'), spin('d-feat-strength', ft.strength ?? 2.0, 'min="0" max="5" step="0.1"'), 'tip.featStrength')}
        <div class="field"><span class="field-label" data-tip="${esc(t('tip.rerank'))}">${t('dev.rerank')}</span><label class="switch"><input type="checkbox" id="d-rerank" ${rr.enabled !== false ? 'checked' : ''}><span class="sw-track"></span></label></div>
        <div class="field"><span class="field-label" data-tip="${esc(t('tip.hookEnabled'))}">${t('dev.hookEnabled')}</span><label class="switch"><input type="checkbox" id="d-hook-enabled" ${ht.enabled !== false ? 'checked' : ''}><span class="sw-track"></span></label></div>
        ${devRow(t('dev.hookMinScene'), spin('d-hook-min-scene', ht.min_scene_sec ?? 110, 'min="30" max="600" step="5"'), 'tip.hookMinScene')}
        ${devRow(t('dev.hookWindow'), spin('d-hook-window', ht.window_sec ?? 90, 'min="20" max="600" step="5"'), 'tip.hookWindow')}
        ${devRow(t('dev.hookMinClip'), spin('d-hook-min-clip', ht.min_clip_sec ?? 55, 'min="15" max="600" step="5"'), 'tip.hookMinClip')}
      </div>
      <div class="info-line" style="margin-bottom:6px"><b>${t('dev.autoTarget')}</b></div>
      <div class="form-grid-3">
        ${devRow(t('dev.autoShare'), spin('d-auto-share', at.share ?? 0.33, 'min="0.05" max="0.9" step="0.01"'), 'tip.autoShare')}
        ${devRow(t('dev.autoMin'), spin('d-auto-min', at.min_minutes ?? 15, 'min="1" max="600" step="1"'), 'tip.autoMin')}
        ${devRow(t('dev.autoMax'), spin('d-auto-max', at.max_minutes ?? 120, 'min="1" max="1440" step="5"'), 'tip.autoMax')}
        ${devRow(t('dev.autoThreshold'), spin('d-auto-threshold', at.threshold ?? 6.0, 'min="0" max="10" step="0.5"'), 'tip.autoThreshold')}
        ${devRow(t('dev.autoGap'), spin('d-auto-gap', at.gap_min ?? 0.75, 'min="0.2" max="3" step="0.05"'), 'tip.autoGap')}
      </div>
      <div class="info-line">${t('dev.smartHint')}</div>
    </section>

    <section class="panel">
      <div class="panel-head"><h2 class="panel-title">${t('dev.whisper')}</h2></div>
      <div class="form-grid-3">
        <div class="field"><span class="field-label" data-tip="${esc(t('tip.whisperModel'))}">${t('sp.model')}</span><div class="seg" id="d-wmodel">${wmodels.map((m) => `<button type="button" data-wm="${esc(m)}" class="${m === s.whisper_model ? 'active' : ''}">${esc(m)}</button>`).join('')}</div></div>
        <div class="field"><span class="field-label" data-tip="${esc(t('tip.parallel'))}">${t('dev.parallel')}</span><div class="seg" id="d-parallel">${[1, 2, 3, 4, 5, 6, 7, 8].map((n) => `<button type="button" data-par="${n}" class="${Number(tc.parallel || 2) === n ? 'active' : ''}">${n}</button>`).join('')}</div></div>
        <label class="field"><span class="field-label" data-tip="${esc(t('tip.language'))}">${t('dev.language')}</span><input id="d-lang" type="text" value="${esc(tc.language || 'auto')}"></label>
        ${devRow(t('dev.beam'), spin('d-beam', tc.beam_size ?? 5, 'min="1" max="10" step="1"'), 'tip.beam')}
        <label class="field"><span class="field-label" data-tip="${esc(t('tip.fallback'))}">${t('dev.fallback')}</span><input id="d-fallback" type="text" value="${esc(s.whisper_fallback_model || 'medium')}"></label>
        <div class="field"><span class="field-label" data-tip="${esc(t('tip.vad'))}">${t('dev.vad')}</span><label class="switch"><input type="checkbox" id="d-vad" ${tc.vad_filter !== false ? 'checked' : ''}><span class="sw-track"></span></label></div>
      </div>
      <div class="info-line">${t('dev.parallelNote')}</div>
      <div class="par-warn" id="d-parallel-warn" style="${Number(tc.parallel || 2) > 3 ? '' : 'display:none'}">${t('dev.parallelWarn')}</div>
    </section>

    <section class="panel">
      <div class="panel-head"><h2 class="panel-title">${t('dev.presets')}</h2></div>
      <div class="form-grid-3">
        ${PRESETS.map((k) => `<div class="field"><span class="field-label" data-tip="${esc(t('tip.cq'))}">${t('set.p.' + k)} · ${t('dev.cq')}</span>${spin('d-cq-' + k, cq[k] ?? '', 'min="0" max="51" step="1"')}</div>`).join('')}
        ${PRESETS.map((k) => `<div class="field"><span class="field-label" data-tip="${esc(t('tip.mbps'))}">${t('set.p.' + k)} · ${t('dev.mbps')}</span>${spin('d-mbps-' + k, mb[k] ?? '', 'min="0.2" max="200" step="1"')}</div>`).join('')}
        ${devRow(t('dev.speed'), spin('d-speed', pr.render_speed ?? 3.2, 'min="0.3" max="20" step="0.1"'), 'tip.speed')}
      </div>
    </section>

    <section class="panel">
      <div class="panel-head"><h2 class="panel-title">${t('dev.render')}</h2></div>
      <div class="form-grid-3">
        <div class="field"><span class="field-label" data-tip="${esc(t('tip.nvenc'))}">${t('dev.nvenc')}</span><div class="seg" id="d-nvenc">${nvencs.map((p) => `<button type="button" data-nv="${esc(p)}" class="${p === curNv ? 'active' : ''}">${esc(p)}</button>`).join('')}</div></div>
        ${devRow(t('dev.lookahead'), spin('d-lookahead', rd.lookahead ?? 32, 'min="0" max="64" step="1"'), 'tip.lookahead')}
        ${devRow(t('dev.maxrate'), `<input id="d-maxrate" type="text" value="${esc(rd.maxrate || '80M')}">`, 'tip.maxrate')}
        ${devRow(t('dev.bufsize'), `<input id="d-bufsize" type="text" value="${esc(rd.bufsize || '160M')}">`, 'tip.bufsize')}
        ${devRow(t('dev.abr'), `<input id="d-abr" type="text" value="${esc(rd.audio_bitrate || '256k')}">`, 'tip.abr')}
      </div>
    </section>

    <section class="panel">
      <div class="panel-head"><h2 class="panel-title">${t('dev.defaults')}</h2></div>
      <div class="form-grid-3">
        ${devRow(t('dev.target'), spin('d-target', s.target_minutes ?? 15, 'min="0" step="1"'), 'tip.defTarget')}
        ${devRow(t('set.pauseSplit'), spin('d-pause_split', sc.pause_split ?? 4, 'min="0.5" step="0.5"'), 'tip.pauseSplit')}
        ${devRow(t('set.maxScene'), spin('d-max_scene', sc.max_scene ?? 150, 'min="20" step="10"'), 'tip.maxScene')}
        ${devRow(t('set.minScene'), spin('d-min_scene', sc.min_scene ?? 15, 'min="0" step="1"'), 'tip.minScene')}
        ${devRow(t('set.padBefore'), spin('d-pad_before', sc.pad_before ?? 0.4, 'min="0" step="0.1"'), 'tip.padBefore')}
        ${devRow(t('set.padAfter'), spin('d-pad_after', sc.pad_after ?? 0.8, 'min="0" step="0.1"'), 'tip.padAfter')}
        ${devRow(t('set.fade'), spin('d-fade', so.fade_seconds ?? 0.1, 'min="0" max="0.5" step="0.05"'), 'tip.fade')}
        ${devRow(t('set.game') + ' (' + t('set.db') + ')', spin('d-game_offset', so.game_offset_db ?? 8, 'min="-24" max="24" step="1"'), 'tip.gameOffset')}
        ${devRow('LUFS', spin('d-loudnorm', so.loudnorm_i ?? -16, 'min="-30" max="-8" step="1"'), 'tip.loudnorm')}
      </div>
    </section>

    <div class="dev-footer">
      <div class="info-line">${t('dev.info')}: ffmpeg ${esc(s.ffmpeg || '-')} · ffprobe ${esc(s.ffprobe || '-')}</div>
      <div class="dev-footer-actions">
        <button class="btn ghost" id="d-reset" data-tip="${esc(t('tip.resetDev'))}">${ic('resetCcw', 15)}${t('dev.reset')}</button>
        <button class="btn primary" id="d-save">${t('common.save')}</button>
      </div>
    </div>
  </div>`);

  bindSpins($('#app'));

  const segActive = (root, attr) => { const b = $(`${root} button.active`); return b ? b.dataset[attr] : null; };
  const bindSeg = (root) => {
    const el = $(root);
    if (!el) return;
    el.onclick = (e) => {
      const btn = e.target.closest('button');
      if (!btn || btn.classList.contains('active')) return;
      $$('button', el).forEach((b) => b.classList.toggle('active', b === btn));
      if (root === '#d-parallel') {
        const warn = $('#d-parallel-warn');
        if (warn) warn.style.display = parseInt(btn.dataset.par, 10) > 3 ? '' : 'none';
      }
    };
  };
  ['#d-wmodel', '#d-parallel', '#d-nvenc'].forEach(bindSeg);

  $('#btn-dev-back').onclick = () => { location.hash = '#/settings'; };

  $('#d-prompt-reset').onclick = async () => {
    try {
      APP = await api('PUT', '/api/settings', { prompt_system: '' });
      toast(t('dev.saved'));
      await renderDev();
    } catch (e) { toast(e.message, 'error'); }
  };

  $('#d-reset').onclick = async () => {
    const ok = await confirmModal(t('dev.resetTitle'), t('dev.resetText'));
    if (!ok) return;
    try {
      APP = await api('POST', '/api/settings/reset-dev');
      toast(t('dev.resetDone'), 'ok');
      await renderDev();
    } catch (e) { toast(e.message, 'error'); }
  };

  $('#d-save').onclick = async () => {
    const v = (id) => $(id).value.trim();
    const n = (id) => parseFloat(v(id));
    const promptVal2 = $('#d-prompt').value.trim();
    const promptToSave = (promptVal2 && promptVal2 !== (s.default_prompt || '').trim()) ? $('#d-prompt').value : '';
    const body = {
      prompt_system: promptToSave,
      rating: { temperature: n('#d-temperature'), max_tokens: parseInt(v('#d-max_tokens'), 10), batch_size: parseInt(v('#d-batch_size'), 10) },
      transcribe: {
        language: v('#d-lang') || 'auto',
        beam_size: parseInt(v('#d-beam'), 10),
        parallel: parseInt(segActive('#d-parallel', 'par') || '2', 10),
        vad_filter: $('#d-vad').checked,
      },
      whisper_model: segActive('#d-wmodel', 'wm') || s.whisper_model,
      whisper_fallback_model: v('#d-fallback') || 'medium',
      presets: {
        cq: Object.fromEntries(PRESETS.map((k) => [k, parseInt(v('#d-cq-' + k), 10)])),
        mbps: Object.fromEntries(PRESETS.map((k) => [k, parseFloat(v('#d-mbps-' + k))])),
        render_speed: n('#d-speed'),
      },
      features: { enabled: $('#d-feat-enabled').checked, motion: $('#d-feat-motion').checked, strength: n('#d-feat-strength') },
      rerank: { enabled: $('#d-rerank').checked },
      hook_trim: {
        enabled: $('#d-hook-enabled').checked,
        min_scene_sec: n('#d-hook-min-scene'),
        window_sec: n('#d-hook-window'),
        min_clip_sec: n('#d-hook-min-clip'),
      },
      auto_target: {
        share: n('#d-auto-share'), min_minutes: n('#d-auto-min'), max_minutes: n('#d-auto-max'),
        threshold: n('#d-auto-threshold'), gap_min: n('#d-auto-gap'),
      },
      render: {
        nvenc_preset: segActive('#d-nvenc', 'nv') || 'p6',
        lookahead: parseInt(v('#d-lookahead'), 10),
        maxrate: v('#d-maxrate'),
        bufsize: v('#d-bufsize'),
        audio_bitrate: v('#d-abr'),
      },
      target_minutes: n('#d-target'),
      scene: {
        pause_split: n('#d-pause_split'), max_scene: n('#d-max_scene'), min_scene: n('#d-min_scene'),
        pad_before: n('#d-pad_before'), pad_after: n('#d-pad_after'),
      },
      sound: { fade_seconds: n('#d-fade'), game_offset_db: n('#d-game_offset'), loudnorm_i: n('#d-loudnorm') },
    };
    try {
      APP = await api('PUT', '/api/settings', body);
      toast(t('dev.saved'));
      await renderDev();
    } catch (e) { toast(e.message, 'error'); }
  };
}

// ---------- editor ----------

const ED = {
  state: null,
  batchId: null,
  clips: [],
  total: 1,
  disabled: [],
  added: new Set(),
  mode: 'final',
  pps: 1,
  playhead: 0,
  selected: null,
  wave: null,
  waveTop: 0,
  waveLoading: false,
  waveError: false,
  waveLoadId: 0,
  videoLoading: false,
  videoError: false,
  playing: false,
  raf: null,
  renderPoll: null,
  renderMtime: 0,
  busy: false,
  excludedOpen: false,
  thumbsT: 0,
  curCi: -2,
  drag: null,
  keyHandler: null,
  resizeHandler: null,
  fsHandler: null,
  fullscreen: false,
  batches: [],
  speed: 1,
  undoStack: [],
  redoStack: [],
  markers: [],
  cutEls: [],
  _speedHudT: null,
  marksDocHandler: null,
};

const ED_SPEEDS = [0.25, 0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4];
const ED_MARK_COLORS = ['#f5c542', '#ef6b5b', '#4cc38a', '#5aa2f7', '#d98fc7'];

function edUpdateLoadingUI() {
  const videoEl = $('#ed-video-loading');
  if (videoEl) {
    const shown = ED.videoLoading || ED.videoError;
    videoEl.classList.toggle('hidden', !shown);
    const spinner = $('.ed-loading-spinner', videoEl);
    if (spinner) spinner.classList.toggle('hidden', ED.videoError);
    setText('#ed-video-loading-text', ED.videoError ? t('ed.videoError') : t('ed.videoLoading'));
  }
  const waveEl = $('#ed-wave-loading');
  if (waveEl) {
    const shown = ED.waveLoading || ED.waveError;
    waveEl.classList.toggle('hidden', !shown);
    const spinner = $('.ed-loading-spinner', waveEl);
    if (spinner) spinner.classList.toggle('hidden', ED.waveError);
    setText('#ed-wave-loading-text', ED.waveError ? t('ed.waveError') : t('ed.waveLoading'));
  }
}

function edModelFromState(st) {
  return (st.clips || []).map((c, i) => ({
    i,
    uid: c.uid || ('i:' + i),
    clip_key: c.clip_key || null,
    final_start: Number(c.final_start || 0),
    duration: Number(c.duration || 0),
    title: c.title || '',
    summary: c.summary || '',
    file: c.file || '',
    file_id: c.file_id || null,
    source_start: Number(c.source_start || 0),
    source_end: Number(c.source_end || 0),
    type: c.type || '',
    score: c.score,
    scene_ids: c.scene_ids || [],
    trimmed: !!c.trimmed,
    cut_of: c.cut_of || null,
    added: !!c.added,
    parts: [{ a: 0, b: Number(c.duration || 0), on: true }],
  }));
}

function edClipOn(c) { return c.parts.some((p) => p.on); }

function edRecompute() {
  ED.disabled = [];
  for (const c of ED.clips) {
    for (const p of c.parts) {
      if (!p.on && p.b - p.a > 1e-3) ED.disabled.push([c.final_start + p.a, c.final_start + p.b]);
    }
  }
}

function edSkipTime(t) {
  let cur = t;
  for (let g = 0; g < 2000; g++) {
    let hit = null;
    for (const iv of ED.disabled) {
      if (cur >= iv[0] - 1e-3 && cur < iv[1] - 1e-3) { hit = iv; break; }
    }
    if (!hit) return cur;
    cur = hit[1];
    if (cur >= ED.total - 0.02) return null;
  }
  return cur;
}

function edClipAt(t) {
  for (const c of ED.clips) {
    if (t >= c.final_start - 1e-3 && t < c.final_start + c.duration) return c.i;
  }
  return ED.clips.length ? ED.clips.length - 1 : -1;
}

function edPartAtTime(t) {
  if (!ED.clips.length) return null;
  const ci = Math.max(0, edClipAt(t));
  const c = ED.clips[ci];
  if (!c || !c.parts.length) return null;
  const local = Math.max(0, Math.min(c.duration, t - c.final_start));
  let pi = c.parts.findIndex((p, i) => local >= p.a - 1e-4 && (local < p.b - 1e-4 || i === c.parts.length - 1));
  if (pi < 0) pi = c.parts.length - 1;
  return { ci, pi };
}

function edVideo() { return $('#ed-video'); }

function edSyncPlayBtn() {
  const btn = $('#ed-play');
  const v = edVideo();
  if (!btn) return;
  const playing = v && !v.paused && !v.ended;
  btn.innerHTML = ic(playing ? 'pause' : 'play', 15);
  btn.dataset.tip = playing ? t('ed.pause') : t('ed.play');
}

function edSyncModeUI() {
  $$('#ed-mode button').forEach((b) => b.classList.toggle('active', b.dataset.mode === ED.mode));
}

function edSetNote(text, kind) {
  const el = $('#ed-note');
  if (!el) return;
  if (!text) { el.className = 'ed-note hidden'; el.textContent = ''; return; }
  el.className = 'ed-note ' + (kind || 'warn');
  el.textContent = text;
}

function edUpdatePlayhead(t) {
  ED.playhead = Math.max(0, Math.min(ED.total, t || 0));
  const ph = $('#ed-playhead');
  if (ph) ph.style.left = (ED.playhead * ED.pps) + 'px';
  const te = $('#ed-time');
  if (te) te.textContent = `${fmtDur(ED.playhead)} / ${fmtDur(ED.total)}`;
  const ci = edClipAt(ED.playhead);
  if (ci !== ED.curCi) {
    ED.curCi = ci;
    $$('#ed-blocks .ed-block').forEach((b) => b.classList.toggle('cur', parseInt(b.dataset.ci, 10) === ci));
    $$('#ed-rows .ed-row').forEach((r) => r.classList.toggle('cur', parseInt(r.dataset.ci, 10) === ci));
  }
  const sel = edPartAtTime(ED.playhead);
  if (sel && (!ED.selected || ED.selected.ci !== sel.ci || ED.selected.pi !== sel.pi)) {
    ED.selected = sel;
    edUpdateSelectionUI();
  }
  for (const it of ED.cutEls) {
    const near = Math.abs(ED.playhead - it.t) < 0.6;
    if (it.near !== near) { it.near = near; it.el.classList.toggle('near', near); }
  }
}

function edSeek(t) {
  if (!ED.state) return;
  t = Math.max(0, Math.min(ED.total - 0.02, t));
  if (ED.mode === 'draft') {
    const nt = edSkipTime(t);
    if (nt !== null && nt < ED.total - 0.02) t = nt;
  }
  const v = edVideo();
  if (v) { try { v.currentTime = t; } catch (e) { /* not ready */ } }
  edUpdatePlayhead(t);
}

function edTogglePlay() {
  const v = edVideo();
  if (!v || !ED.state) return;
  if (v.paused) {
    if (v.playbackRate !== ED.speed) v.playbackRate = ED.speed;
    if (ED.mode === 'draft') {
      const nt = edSkipTime(v.currentTime);
      if (nt === null) { try { v.currentTime = 0; } catch (e) { /* ignore */ } }
      else if (nt > v.currentTime + 0.02) { try { v.currentTime = Math.min(nt, ED.total - 0.05); } catch (e) { /* ignore */ } }
    }
    v.play().catch(() => {});
  } else {
    v.pause();
  }
}

function edFrameLoop() {
  ED.raf = null;
  if (!ED.playing || route.name !== 'editor') return;
  const v = edVideo();
  if (v) {
    if (ED.mode === 'draft' && !v.seeking && !ED.drag) {
      const nt = edSkipTime(v.currentTime);
      if (nt === null) {
        v.pause();
        try { v.currentTime = Math.max(0, ED.total - 0.05); } catch (e) { /* ignore */ }
      } else if (nt > v.currentTime + 0.02) {
        try { v.currentTime = Math.min(nt, ED.total - 0.05); } catch (e) { /* ignore */ }
      }
    }
    edUpdatePlayhead(v.currentTime);
  }
  if (ED.playing) ED.raf = requestAnimationFrame(edFrameLoop);
}

function edJumpScene(dir) {
  if (!ED.clips.length) return;
  const raw = [0, Math.max(0, ED.total - 0.05)];
  for (const c of ED.clips) {
    raw.push(c.final_start);
    for (let i = 1; i < c.parts.length; i++) raw.push(c.final_start + c.parts[i].a);
  }
  raw.sort((a, b) => a - b);
  const pts = [];
  for (const p of raw) {
    if (!pts.length || p - pts[pts.length - 1] > 0.12) pts.push(p);
  }
  const t = ED.playhead;
  let target = 0;
  if (dir > 0) {
    const found = pts.find((p) => p > t + 0.12);
    target = found !== undefined ? found : Math.max(0, ED.total - 0.05);
  } else {
    for (const p of pts) { if (p < t - 0.45) target = p; }
  }
  edSeek(Math.min(ED.total - 0.05, target + 0.02));
}

function edSetSpeed(sp, hud) {
  ED.speed = Math.max(0.25, Math.min(4, sp));
  const v = edVideo();
  if (v) { try { v.playbackRate = ED.speed; } catch (e) { /* ignore */ } }
  const btn = $('#ed-speed');
  if (btn) {
    btn.textContent = ED.speed + 'x';
    btn.classList.toggle('active', ED.speed !== 1);
  }
  if (hud) {
    const el = $('#ed-speed-hud');
    if (el) {
      el.textContent = ED.speed + 'x';
      el.classList.remove('hidden');
      clearTimeout(ED._speedHudT);
      ED._speedHudT = setTimeout(() => el.classList.add('hidden'), 950);
    }
  }
}

function edStepSpeed(dir) {
  let idx = ED_SPEEDS.findIndex((s) => Math.abs(s - ED.speed) < 1e-6);
  if (idx < 0) {
    let best = 0;
    ED_SPEEDS.forEach((s, i) => { if (Math.abs(s - ED.speed) < Math.abs(ED_SPEEDS[best] - ED.speed)) best = i; });
    idx = best;
  }
  const ni = Math.max(0, Math.min(ED_SPEEDS.length - 1, idx + dir));
  edSetSpeed(ED_SPEEDS[ni], true);
}

function edUpdateSelectionUI() {
  const sel = ED.selected;
  $$('#ed-blocks .ed-pblock').forEach((b) => b.classList.toggle('sel', !!sel && +b.dataset.ci === sel.ci && +b.dataset.pi === sel.pi));
  $$('#ed-list .ed-pchip').forEach((b) => b.classList.toggle('sel', !!sel && +b.dataset.ci === sel.ci && +b.dataset.pi === sel.pi));
}

function edSnapshot() {
  const parts = {};
  for (const c of ED.clips) parts[c.uid] = c.parts.map((p) => [p.a, p.b, p.on]);
  return { parts, added: Array.from(ED.added), selected: ED.selected ? { ...ED.selected } : null };
}

function edUpdateUndoBtns() {
  const u = $('#ed-undo'), r = $('#ed-redo');
  const dis = !ED.state || !!ED.state.rendering;
  if (u) u.disabled = dis || !ED.undoStack.length;
  if (r) r.disabled = dis || !ED.redoStack.length;
}

function edPushUndo() {
  if (!ED.state || ED.state.rendering) return;
  ED.undoStack.push(edSnapshot());
  if (ED.undoStack.length > 100) ED.undoStack.shift();
  ED.redoStack = [];
  edUpdateUndoBtns();
}

function edRestoreSnap(snap) {
  for (const c of ED.clips) {
    const arr = snap.parts[c.uid];
    if (arr && arr.length) {
      const ok = arr.filter((x) => x[1] - x[0] > 1e-3).map((x) => ({ a: x[0], b: x[1], on: !!x[2] }));
      if (ok.length) c.parts = ok;
    }
  }
  ED.added = new Set(snap.added || []);
  ED.selected = snap.selected || null;
  edAfterChange();
}

function edUndo() {
  if (!ED.undoStack.length || !ED.state || ED.state.rendering) return;
  ED.redoStack.push(edSnapshot());
  edRestoreSnap(ED.undoStack.pop());
}

function edRedo() {
  if (!ED.redoStack.length || !ED.state || ED.state.rendering) return;
  ED.undoStack.push(edSnapshot());
  edRestoreSnap(ED.redoStack.pop());
}

function edCanRender() {
  const st = ED.state;
  if (!st) return false;
  if (st.rendering) return false;
  if (st.block_reason) return false;
  const anyOn = ED.clips.some((c) => c.parts.some((p) => p.on));
  if (!anyOn && !ED.added.size) return false;
  return true;
}

function edUpdateStats() {
  const el = $('#ed-stats');
  if (!el || !ED.state) return;
  let dur = 0, onParts = 0, baseDur = 0;
  ED.clips.forEach((c) => { baseDur += c.duration; c.parts.forEach((p) => { if (p.on) { dur += p.b - p.a; onParts++; } }); });
  let txt = t('ed.stat', { clips: onParts, min: fmtMin(dur) });
  txt += ' · ' + t('ed.statBase', { clips: ED.clips.length, min: fmtMin(baseDur) });
  const cutsN = ED.clips.reduce((a, c) => a + (c.parts.length - 1), 0);
  if (cutsN) txt += ' · ' + t('ed.cutsN', { n: cutsN });
  if (ED.added.size) txt += ' · ' + t('ed.addedN', { n: ED.added.size });
  el.textContent = txt;
  const rbtn = $('#ed-render');
  if (rbtn && !(ED.state && ED.state.rendering)) rbtn.disabled = !edCanRender();
  edUpdateUndoBtns();
}

function edShowRenderState(st) {
  const bar = $('#ed-render-bar');
  const cancelBtn = $('#ed-cancel');
  const rbtn = $('#ed-render');
  const txt = $('#ed-render-txt');
  if (!bar) return;
  if (st.rendering) {
    bar.classList.remove('hidden');
    if (cancelBtn) cancelBtn.classList.remove('hidden');
    const raw = st.stage || '';
    const tr = t('stage.' + raw);
    const stage = (raw && tr !== 'stage.' + raw) ? tr : raw;
    setText('#ed-render-stage', [stage, st.stage_detail || ''].filter(Boolean).join(' · '));
    setText('#ed-render-pct', Math.round(st.progress || 0) + '%');
    const fill = $('#ed-render-fill');
    if (fill) fill.style.transform = `scaleX(${(st.progress || 0) / 100})`;
    if (txt) txt.textContent = t('ed.rendering');
    if (rbtn) rbtn.disabled = true;
    edSetNote('');
  } else {
    bar.classList.add('hidden');
    if (cancelBtn) cancelBtn.classList.add('hidden');
    if (txt) txt.textContent = t('ed.render');
    if (rbtn) rbtn.disabled = !edCanRender();
    let note = '', kind = 'warn';
    if (st.error) { note = t('ed.err', { msg: st.error }); kind = 'err'; }
    else if (st.block_reason) note = t('ed.busy', { reason: st.block_reason });
    else if (st.batch && st.batch.archived && !st.clips_ready) note = t('ed.noCacheWarn');
    edSetNote(note, kind);
  }
  edUpdateUndoBtns();
}

function edRenderList() {
  if (!ED.state) return;
  const el = $('#ed-list');
  if (!el) return;
  const keepTop = el.scrollTop;
  const n = ED.clips.length;
  let html = `<div class="ed-list-head"><div><div class="ed-list-title">${t('ed.clips')} <span class="count">${n}</span></div><div class="ed-list-sub">${t('ed.clipsSub')}</div></div></div><div class="ed-rows" id="ed-rows">`;
  if (!n) {
    html += `<div class="muted sm" style="padding:8px 2px">${t('ed.noScenesLeft')}</div>`;
  }
  html += ED.clips.map((c, ci) => {
    const on = edClipOn(c);
    const thumbUrl = `/api/batches/${ED.batchId}/editor/thumb?i=${ci}&t=${ED.thumbsT}`;
    const scCls = c.score != null ? (c.score >= 7 ? 'sc-hi' : c.score >= 5 ? 'sc-mid' : 'sc-low') : '';
    const scHtml = c.score != null ? `<span class="score-badge ${scCls}">${Math.round(c.score)}</span>` : '';
    const tHtml = c.type ? `<span class="type-badge ${TYPE_CLASS[canonType(c.type)] || ''}">${esc(displayType(c.type))}</span>` : '';
    const meta = [fmtDur(c.duration), c.file].filter(Boolean).map((x) => esc(x)).join(' · ') + (c.trimmed ? ' · hook' : '');
    const partsHtml = c.parts.length > 1
      ? `<div class="ed-parts">${c.parts.map((p, pi) => `<span class="ed-pchip ${p.on ? '' : 'off'} ${ED.selected && ED.selected.ci === ci && ED.selected.pi === pi ? 'sel' : ''}" data-ci="${ci}" data-pi="${pi}">
            <input type="checkbox" data-toggle-pi="${pi}" data-ci2="${ci}" ${p.on ? 'checked' : ''}><span class="pchip-t">${pi + 1}: ${fmtDur(p.a)}–${fmtDur(p.b)}</span></span>`).join('')}</div>`
      : '';
    return `<div class="ed-row ${on ? '' : 'off'} ${ci === ED.curCi ? 'cur' : ''}" data-ci="${ci}">
      <input type="checkbox" data-toggle-ci="${ci}" ${on ? 'checked' : ''} class="ed-row-chk">
      <span class="ed-idx num">${ci + 1}</span>
      <div class="ed-thumb"><img loading="lazy" src="${thumbUrl}" alt=""></div>
      <div class="ed-row-main">
        <div class="ed-row-title">${esc(c.title || c.file || '-')}</div>
        <div class="ed-row-meta">${meta}</div>
        ${partsHtml}
      </div>
      <div class="ed-row-badges">${scHtml}${tHtml}</div>
    </div>`;
  }).join('');
  html += `</div>`;

  const ex = ED.state.excluded || [];
  if (ex.length) {
    const okMap = ED.state.files_ok || {};
    html += `<details class="ed-add" id="ed-add" ${ED.excludedOpen ? 'open' : ''}>
      <summary><span class="chev">${ic('chevronRight', 13)}</span><span data-tip="${esc(t('tip.edAdd'))}">${t('ed.addTitle')} <span class="count">${ex.length}</span></span></summary>
      <div class="ed-add-hint">${t('ed.addHint')}</div>
      <div class="ed-add-rows">
        ${ex.map((s) => {
          const srcOk = okMap[String(s.file_id)] !== false;
          const chk = ED.added.has(s.id);
          return `<label class="ed-add-row ${chk ? 'on' : ''} ${srcOk ? '' : 'disabled'}">
            <input type="checkbox" data-add-scene="${s.id}" ${chk ? 'checked' : ''} ${srcOk ? '' : 'disabled'}>
            <span class="ed-add-main"><span class="ed-add-title">${esc(s.title || '-')}</span>
            <span class="ed-add-meta">${fmtDur(s.start_sec)}–${fmtDur(s.end_sec)} · ${fmtDur(s.duration)} · ${esc(s.file || '')}${srcOk ? '' : ' · ' + t('ed.addNoSrc')}</span></span>
            ${chk ? `<span class="ed-add-tag">${t('ed.addedTag')}</span>` : ''}
          </label>`;
        }).join('')}
      </div>
    </details>`;
  }
  el.innerHTML = html;
  el.scrollTop = keepTop;

  el.onchange = (e) => {
    const tt = e.target;
    if (!tt || !tt.dataset) return;
    if (tt.dataset.toggleCi != null) {
      const ci = parseInt(tt.dataset.toggleCi, 10);
      edPushUndo();
      edToggleClip(ci, tt.checked);
    } else if (tt.dataset.togglePi != null) {
      const ci = parseInt(tt.dataset.ci2, 10), pi = parseInt(tt.dataset.togglePi, 10);
      edPushUndo();
      edTogglePart(ci, pi);
    } else if (tt.dataset.addScene != null) {
      const sid = parseInt(tt.dataset.addScene, 10);
      edPushUndo();
      if (tt.checked) ED.added.add(sid); else ED.added.delete(sid);
      edAfterChange();
    }
  };
  el.onclick = (e) => {
    if (e.target.closest('details, summary, label.ed-add-row')) return;
    const chip = e.target.closest('.ed-pchip');
    if (chip) {
      if (e.target.tagName === 'INPUT') return;
      const ci = parseInt(chip.dataset.ci, 10), pi = parseInt(chip.dataset.pi, 10);
      ED.selected = { ci, pi };
      const c = ED.clips[ci];
      if (c && c.parts[pi]) {
        const p = c.parts[pi];
        edSeek(c.final_start + p.a + Math.min(0.03, (p.b - p.a) * 0.25));
        ED.selected = { ci, pi };
        edUpdateSelectionUI();
      }
      return;
    }
    const row = e.target.closest('.ed-row');
    if (!row) return;
    if (e.target.closest('.ed-row-chk')) return;
    const ci = parseInt(row.dataset.ci, 10);
    const c = ED.clips[ci];
    if (!c) return;
    ED.selected = { ci, pi: 0 };
    edSeek(c.final_start + 0.02);
  };
  const det = $('#ed-add');
  if (det) det.addEventListener('toggle', () => { ED.excludedOpen = det.open; });
}

function edRenderAdds() {
  const layer = $('#ed-add-layer');
  const inner = $('#ed-tl-inner');
  if (!layer || !inner) return;
  inner.classList.toggle('has-adds', ED.added.size > 0);
  if (!ED.added.size) { layer.innerHTML = ''; return; }
  const fOrder = ED.state.files_order || {};
  const fallbackFo = {};
  let fb = 0;
  ED.clips.forEach((c) => { if (fallbackFo[c.file_id] === undefined) fallbackFo[c.file_id] = fb++; });
  const foOf = (fid) => (fOrder[String(fid)] !== undefined ? fOrder[String(fid)] : (fallbackFo[fid] !== undefined ? fallbackFo[fid] : 100000));

  const seq = [];
  for (const c of ED.clips) {
    c.parts.forEach((p) => {
      if (p.on) seq.push({ fo: foOf(c.file_id), ss: c.source_start + p.a, add: 0, t0: c.final_start + p.a, t1: c.final_start + p.b, title: c.title || c.file || '' });
    });
  }
  const ex = ED.state.excluded || [];
  for (const sid of ED.added) {
    const s = ex.find((x) => x.id === sid);
    if (s) seq.push({ fo: foOf(s.file_id), ss: Number(s.start_sec || 0), add: 1, sid, dur: Number(s.duration || 0) || 10, title: s.title || s.file || '' });
  }
  seq.sort((a, b) => (a.fo - b.fo) || (a.ss - b.ss) || (a.add - b.add));

  let html = '';
  let prevRight = -Infinity;
  seq.forEach((it, idx) => {
    if (!it.add) return;
    let posT = 0, rel = '';
    let nextIdx = -1, prevIdx = -1;
    for (let j = idx + 1; j < seq.length; j++) { if (!seq[j].add) { nextIdx = j; break; } }
    for (let j = idx - 1; j >= 0; j--) { if (!seq[j].add) { prevIdx = j; break; } }
    if (nextIdx >= 0) {
      posT = seq[nextIdx].t0;
      rel = (prevIdx >= 0 ? seq[prevIdx].title + ' → ' : '') + seq[nextIdx].title;
    } else if (prevIdx >= 0) {
      posT = seq[prevIdx].t1;
      rel = seq[prevIdx].title;
    }
    const guideX = posT * ED.pps;
    const w = Math.max(36, Math.min(220, it.dur * ED.pps));
    const x = Math.max(guideX, prevRight + 6);
    prevRight = x + w;
    const tip = `${it.title} (+${fmtDur(it.dur)}) · ${rel}\n${t('ed.addPosInfo')}`;
    html += `<div class="ed-add-guide" style="left:${guideX.toFixed(1)}px"></div>`;
    html += `<div class="ed-add-block" style="left:${x.toFixed(1)}px;width:${w.toFixed(1)}px" data-tip="${esc(tip)}">+ ${esc(it.title)}</div>`;
  });
  layer.innerHTML = html;
}

function edRenderMarkers() {
  const pins = $('#ed-ruler-marks');
  const lines = $('#ed-markers-lines');
  const mbtn = $('#ed-marks-menu');
  if (pins) {
    pins.innerHTML = ED.markers.map((m) => `<div class="ed-mark-pin" data-mid="${esc(m.id)}" style="left:${(m.t * ED.pps).toFixed(1)}px;background:${m.color}" data-tip="${esc(m.label)} · ${fmtDur(m.t)}"></div>`).join('');
  }
  if (lines) {
    lines.innerHTML = ED.markers.map((m) => `<div class="ed-mark-line" style="left:${(m.t * ED.pps).toFixed(1)}px;border-left-color:${m.color}"></div>`).join('');
  }
  if (mbtn) mbtn.innerHTML = `${t('ed.markShort')}${ED.markers.length ? ` <span class="count">${ED.markers.length}</span>` : ''} ▾`;
}

function edRenderTimeline() {
  const inner = $('#ed-tl-inner');
  if (!inner || !ED.state) return;
  const pps = ED.pps, total = ED.total;
  inner.style.width = Math.max(10, total * pps) + 'px';
  const steps = [0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600];
  let step = steps[0];
  for (const s of steps) {
    if (s * pps >= 74 && total / s <= 400) { step = s; break; }
    step = s;
  }
  while (step * pps < 40 && steps.indexOf(step) < steps.length - 1) step = steps[steps.indexOf(step) + 1];
  let ticks = '';
  for (let t = 0; t <= total + 1e-6; t += step) {
    ticks += `<div class="ed-tick" style="left:${(t * pps).toFixed(1)}px"><span>${fmtDur(t)}</span></div>`;
  }
  const ruler = $('#ed-ruler');
  if (ruler) ruler.innerHTML = ticks;
  const bl = $('#ed-blocks');
  if (!bl) return;
  bl.innerHTML = ED.clips.map((c, ci) => {
    const left = c.final_start * pps;
    const width = Math.max(1.5, c.duration * pps);
    const on = edClipOn(c);
    const thumb = ED.thumbsT ? `background-image:url('/api/batches/${ED.batchId}/editor/thumb?i=${ci}&t=${ED.thumbsT}')` : '';
    const parts = c.parts.map((p, pi) => {
      const pl = c.duration > 0 ? (p.a / c.duration) * 100 : 0;
      const pw = c.duration > 0 ? ((p.b - p.a) / c.duration) * 100 : 100;
      const sel = ED.selected && ED.selected.ci === ci && ED.selected.pi === pi;
      return `<div class="ed-pblock ${p.on ? '' : 'off'} ${sel ? 'sel' : ''}" data-ci="${ci}" data-pi="${pi}" style="left:${pl}%;width:${pw}%"></div>`;
    }).join('');
    return `<div class="ed-block ${on ? '' : 'off'} ${ci === ED.curCi ? 'cur' : ''}" data-ci="${ci}" style="left:${left.toFixed(1)}px;width:${width.toFixed(1)}px">
      <div class="ed-block-img" style="${thumb}"></div>
      <div class="ed-block-parts">${parts}</div>
      <div class="ed-block-label">${ci + 1}. ${esc(c.title || c.file || '')}</div>
    </div>`;
  }).join('');

  const cutsEl = $('#ed-cuts');
  ED.cutEls = [];
  if (cutsEl) {
    let ch = '';
    const list = [];
    ED.clips.forEach((c) => {
      for (let i = 1; i < c.parts.length; i++) {
        const ct = c.final_start + c.parts[i].a;
        list.push({ t: ct, label: `${t('ed.cutTip', { t: fmtDur(ct) })} · ${esc(c.title || '')}` });
      }
    });
    list.forEach((item) => {
      ch += `<div class="ed-cut" data-t="${item.t}" style="left:${(item.t * pps).toFixed(1)}px" data-tip="${item.label}"></div>`;
    });
    cutsEl.innerHTML = ch;
    $$('#ed-cuts .ed-cut').forEach((el) => ED.cutEls.push({ el, t: parseFloat(el.dataset.t) || 0 }));
  }
  edRenderAdds();
  edRenderMarkers();
  edUpdatePlayhead(ED.playhead);
}

function edMaxPps() {
  const sc = $('#ed-tl-scroll');
  const w = sc ? sc.clientWidth : 600;
  const fit = (Math.max(80, w) - 4) / Math.max(1, ED.total);
  return Math.max(30, fit * 2);
}
function edMinPps() {
  const sc = $('#ed-tl-scroll');
  const w = sc ? sc.clientWidth : 600;
  return Math.max(0.02, (Math.max(80, w) - 4) / Math.max(1, ED.total));
}

function edDrawWave() {
  const cv = $('#ed-wave');
  const sc = $('#ed-tl-scroll');
  if (!cv || !sc) return;
  const w = Math.max(1, sc.clientWidth);
  const h = 44;
  const dpr = window.devicePixelRatio || 1;
  cv.style.width = w + 'px';
  cv.style.height = h + 'px';
  cv.width = Math.round(w * dpr);
  cv.height = Math.round(h * dpr);
  const ctx = cv.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  const mid = h / 2;
  const cs = getComputedStyle(document.documentElement);
  const col = (cs.getPropertyValue('--muted') || '#888').trim() || '#888';
  const peaks = ED.wave && ED.wave.peaks;
  const step = (ED.wave && ED.wave.step) || 0.1;
  if (!peaks || !peaks.length) return;
  const scroll = sc.scrollLeft;
  const pps = ED.pps;
  const totalP = peaks.length;
  ctx.fillStyle = col;
  for (let x = 0; x < w; x++) {
    const t0 = (scroll + x) / pps;
    const t1 = (scroll + x + 1) / pps;
    let i0 = Math.floor(t0 / step);
    let i1 = Math.max(i0, Math.floor((t1 - 1e-9) / step));
    if (i1 < 0 || i0 >= totalP) continue;
    i0 = Math.max(0, i0);
    i1 = Math.min(totalP - 1, i1);
    let mx = 0;
    for (let i = i0; i <= i1; i++) { if (peaks[i] > mx) mx = peaks[i]; }
    const top = ED.waveTop || 255;
    const hh = Math.max(0.5, Math.pow(Math.min(1, mx / top), 0.8) * (h / 2 - 1));
    ctx.fillRect(x, mid - hh, 1, hh * 2);
  }
  const dis = ED.disabled;
  if (dis.length) {
    for (const iv of dis) {
      const x0 = iv[0] * pps - scroll;
      const x1 = iv[1] * pps - scroll;
      if (x1 < 0 || x0 > w) continue;
      const bx = Math.max(0, x0), bw = Math.min(w, x1) - bx;
      ctx.fillStyle = 'rgba(25, 6, 10, 0.62)';
      ctx.fillRect(bx, 0, bw, h);
      ctx.fillStyle = '#ef4444';
      ctx.fillRect(bx, 0, bw, 2);
      ctx.fillRect(bx, h - 2, bw, 2);
    }
  }
}

function edFitZoom(keepPos) {
  const sc = $('#ed-tl-scroll');
  if (!sc) return;
  const w = sc.clientWidth || 600;
  ED.pps = Math.max(0.02, Math.min(edMaxPps(), (w - 4) / Math.max(1, ED.total)));
  edRenderTimeline();
  if (!keepPos) sc.scrollLeft = 0;
  edDrawWave();
}

function edZoomBy(factor) {
  const sc = $('#ed-tl-scroll');
  if (!sc) return;
  const mx = sc.clientWidth / 2;
  const anchorT = (sc.scrollLeft + mx) / ED.pps;
  const np = Math.max(edMinPps(), Math.min(edMaxPps(), ED.pps * factor));
  if (Math.abs(np - ED.pps) < 1e-6) return;
  ED.pps = np;
  edRenderTimeline();
  sc.scrollLeft = Math.max(0, anchorT * np - mx);
  edDrawWave();
}

async function edLoadWave(bid) {
  const loadId = ++ED.waveLoadId;
  ED.wave = null;
  ED.waveLoading = true;
  ED.waveError = false;
  edUpdateLoadingUI();
  edDrawWave();
  let failed = false;
  try {
    const data = await api('GET', `/api/batches/${bid}/editor/wave?t=${ED.thumbsT}`);
    if (ED.batchId === bid && loadId === ED.waveLoadId && data && data.peaks && data.peaks.length) {
      let top = 0;
      for (const p of data.peaks) { if (p > top) top = p; }
      ED.wave = data;
      ED.waveTop = Math.max(24, Math.min(255, Math.round(top * 1.15)));
    } else if (ED.batchId === bid && loadId === ED.waveLoadId) failed = true;
  } catch (e) { failed = true; }
  if (ED.batchId === bid && loadId === ED.waveLoadId) {
    ED.waveLoading = false;
    ED.waveError = failed;
    edUpdateLoadingUI();
    edDrawWave();
  }
}

function edAfterChange() {
  edRecompute();
  ED.curCi = -2;
  edRenderList();
  edRenderTimeline();
  edUpdateStats();
  edUpdatePlayhead(ED.playhead);
  edDrawWave();
}

function edToggleClip(ci, on) {
  const c = ED.clips[ci];
  if (!c) return;
  c.parts.forEach((p) => { p.on = on; });
  edAfterChange();
}

function edTogglePart(ci, pi) {
  const c = ED.clips[ci];
  if (!c || !c.parts[pi]) return;
  c.parts[pi].on = !c.parts[pi].on;
  edAfterChange();
  ED.selected = { ci, pi };
  edUpdateSelectionUI();
}

function edCutAtPlayhead() {
  if (!ED.state || ED.state.rendering) return;
  const tp = ED.playhead;
  const ci = edClipAt(tp);
  if (ci < 0) return;
  const c = ED.clips[ci];
  const local = Math.max(0, Math.min(c.duration, tp - c.final_start));
  const pi = c.parts.findIndex((p) => local > p.a + 0.2 && local < p.b - 0.2);
  if (pi < 0) return;
  edPushUndo();
  const p = c.parts[pi];
  c.parts.splice(pi, 1, { a: p.a, b: local, on: p.on }, { a: local, b: p.b, on: p.on });
  edAfterChange();
  ED.selected = { ci, pi: pi + 1 };
  edUpdateSelectionUI();
  toast(t('ed.cutDone'));
}

function edMarksKey(bid) { return 'nr_ed_marks_' + bid; }

function edLoadMarkers(bid) {
  ED.markers = [];
  try {
    const raw = JSON.parse(localStorage.getItem(edMarksKey(bid)) || '[]');
    if (Array.isArray(raw)) {
      ED.markers = raw.filter((m) => m && typeof m.t === 'number' && isFinite(m.t)).map((m) => ({
        id: String(m.id || ('m' + Math.random().toString(36).slice(2, 9))),
        t: Math.max(0, m.t),
        label: String(m.label || '').slice(0, 120),
        color: ED_MARK_COLORS.includes(m.color) ? m.color : ED_MARK_COLORS[0],
      })).sort((a, b) => a.t - b.t);
    }
  } catch (e) { ED.markers = []; }
}

function edSaveMarkers() {
  try { localStorage.setItem(edMarksKey(ED.batchId), JSON.stringify(ED.markers)); } catch (e) { /* full */ }
}

function edAddMarker() {
  if (!ED.state || ED.state.rendering) return;
  const mt = Math.round(ED.playhead * 100) / 100;
  const near = ED.markers.find((m) => Math.abs(m.t - mt) < 0.08);
  if (near) { edOpenMarkerModal(near.id); return; }
  const m = {
    id: 'm' + Date.now().toString(36) + Math.floor(Math.random() * 1000),
    t: mt,
    label: t('ed.markDefault', { n: ED.markers.length + 1 }),
    color: ED_MARK_COLORS[ED.markers.length % ED_MARK_COLORS.length],
  };
  ED.markers.push(m);
  ED.markers.sort((a, b) => a.t - b.t);
  edSaveMarkers();
  edRenderMarkers();
  edRenderMarksPopList();
  toast(t('ed.markAddedToast', { t: fmtDur(mt) }));
}

function edOpenMarkerModal(mid) {
  const m = ED.markers.find((x) => x.id === mid);
  if (!m) return;
  openModal(t('ed.markLabel'), `
    <div class="field"><span class="field-label">${t('ed.markLabel')}</span><input type="text" id="em-label" maxlength="120" value="${esc(m.label)}"></div>
    <div class="field" style="margin-top:10px"><span class="field-label">${t('ed.markColor')}</span>
      <div class="em-colors">${ED_MARK_COLORS.map((col) => `<button type="button" class="em-color ${col === m.color ? 'sel' : ''}" data-color="${col}" style="background:${col}"></button>`).join('')}</div>
    </div>
    <div class="muted sm" style="margin-top:8px">${fmtDur(m.t)}</div>
    <div class="modal-actions">
      <button class="btn danger" id="em-del" style="margin-right:auto">${t('ed.markDelete')}</button>
      <button class="btn" data-close>${t('common.cancel')}</button>
      <button class="btn" id="em-go">${t('ed.markGo')}</button>
      <button class="btn primary" id="em-save">${t('ed.markSave')}</button>
    </div>`,
    (modal, close) => {
      let color = m.color;
      const inp = modal.querySelector('#em-label');
      setTimeout(() => { try { inp.focus(); inp.select(); } catch (e) { /* ignore */ } }, 30);
      const doSave = () => {
        m.label = (inp.value || '').trim() || t('ed.markDefault', { n: 1 });
        m.color = color;
        edSaveMarkers();
        edRenderMarkers();
        close();
      };
      modal.querySelectorAll('.em-color').forEach((b) => {
        b.onclick = () => { color = b.dataset.color; modal.querySelectorAll('.em-color').forEach((x) => x.classList.toggle('sel', x === b)); };
      });
      modal.querySelector('#em-save').onclick = doSave;
      inp.onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); doSave(); } };
      modal.querySelector('#em-go').onclick = () => { close(); edSeek(m.t + 0.01); };
      modal.querySelector('#em-del').onclick = () => {
        ED.markers = ED.markers.filter((x) => x.id !== mid);
        edSaveMarkers();
        edRenderMarkers();
        close();
      };
    });
}

function edRenderMarksPopList() {
  const pop = $('#ed-marks-pop');
  if (!pop) return;
  if (!ED.markers.length) {
    pop.innerHTML = `<div class="ed-marks-empty">${t('ed.marksEmpty')}</div>`;
    return;
  }
  pop.innerHTML = ED.markers.map((m) => `<div class="ed-mrow" data-mid="${esc(m.id)}">
    <span class="ed-mdot" style="background:${m.color}"></span>
    <span class="mono sm">${fmtDur(m.t)}</span>
    <span class="ed-mlabel" data-mgo="${esc(m.id)}">${esc(m.label || t('ed.markDefault', { n: 1 }))}</span>
    <button type="button" class="icon-btn ed-medit" data-medit="${esc(m.id)}" data-tip="${esc(t('ed.markLabel'))}">${ic('wrench', 12)}</button>
    <button type="button" class="icon-btn ed-mdel" data-mdel="${esc(m.id)}" data-tip="${esc(t('ed.markDelete'))}">${ic('x', 12)}</button>
  </div>`).join('');
}

function edCloseMarksPop() {
  const pop = $('#ed-marks-pop');
  if (pop) pop.classList.add('hidden');
  if (ED.marksDocHandler) { document.removeEventListener('mousedown', ED.marksDocHandler); ED.marksDocHandler = null; }
}

function edToggleMarksPop() {
  const pop = $('#ed-marks-pop');
  if (!pop) return;
  if (!pop.classList.contains('hidden')) { edCloseMarksPop(); return; }
  edRenderMarksPopList();
  pop.classList.remove('hidden');
  ED.marksDocHandler = (e) => {
    if (!e.target.closest('.ed-marks-wrap')) edCloseMarksPop();
  };
  document.addEventListener('mousedown', ED.marksDocHandler);
}

function edApplyState(st) {
  ED.state = st;
  ED.clips = edModelFromState(st);
  ED.total = Math.max(1, ED.clips.reduce((a, c) => a + c.duration, 0), Number((st.output || {}).duration || 0));
  ED.added = new Set();
  ED.selected = null;
  ED.undoStack = [];
  ED.redoStack = [];
  ED.thumbsT = st.thumb_t || 0;
  ED.renderMtime = (st.output || {}).mtime || 0;
  ED.curCi = -2;
  ED.playhead = 0;
  ED.wave = null;
  ED.waveTop = 0;
  ED.waveLoading = false;
  ED.waveError = false;
  ED.videoLoading = true;
  ED.videoError = false;
  edUpdateLoadingUI();
  edLoadMarkers(ED.batchId);
  edRecompute();
  edCloseMarksPop();
  const v = edVideo();
  if (v) {
    try { v.pause(); } catch (e) { /* ignore */ }
    try { v.playbackRate = ED.speed; } catch (e) { /* ignore */ }
    v.src = `/api/batches/${ED.batchId}/final.mp4?t=${(st.output || {}).mtime || 0}`;
    v.load();
  }
  edRenderList();
  edFitZoom(false);
  edUpdateStats();
  edUpdatePlayhead(0);
  edShowRenderState(st);
  edSyncPlayBtn();
  edSetSpeed(ED.speed, false);
  if (st.rendering) edStartPoll();
  else edStopPoll();
  edLoadWave(ED.batchId);
}

function edStopPoll() {
  if (ED.renderPoll) { clearInterval(ED.renderPoll); ED.renderPoll = null; }
}

function edStartPoll() {
  if (ED.renderPoll) return;
  ED.renderPoll = setInterval(async () => {
    if (route.name !== 'editor' || !ED.batchId || ED.busy) return;
    ED.busy = true;
    const bid = ED.batchId;
    try {
      const st = await api('GET', `/api/batches/${bid}/editor`);
      if (route.name !== 'editor' || ED.batchId !== bid) return;
      const wasRendering = !!(ED.state && ED.state.rendering);
      if (st.rendering) {
        ED.state = { ...ED.state, rendering: true, stage: st.stage, stage_detail: st.stage_detail, progress: st.progress };
        edShowRenderState(ED.state);
      } else if (wasRendering) {
        edStopPoll();
        const full = await api('GET', `/api/batches/${bid}/editor`);
        if (route.name !== 'editor' || ED.batchId !== bid) return;
        if (full.error) {
          edApplyState(full);
          toast(t('ed.err', { msg: full.error }), 'error');
        } else {
          const changed = !ED.renderMtime || (full.output && full.output.mtime !== ED.renderMtime);
          edApplyState(full);
          if (changed) toast(t('ed.done', { n: ED.clips.length, min: fmtMin(ED.total / 60) }), 'ok');
          else toast(t('ed.cancelled'), 'warn');
        }
      }
    } catch (e) { /* transient */ }
    finally { ED.busy = false; }
  }, 1200);
}

function edRebuildModal() {
  return new Promise((resolve) => {
    let done = false;
    const finish = (v) => {
      if (done) return;
      done = true;
      document.removeEventListener('keydown', onEsc, true);
      resolve(v);
    };
    function onEsc(e) { if (e.key === 'Escape') finish(null); }
    document.addEventListener('keydown', onEsc, true);
    openModal(t('ed.confirmTitle'), `<div class="m-text">${esc(t('ed.confirmText'))}</div>
      <div class="modal-actions ed-rebuild-actions">
        <button class="btn" id="ed-rb-cancel" data-close>${t('common.cancel')}</button>
        <button class="btn" id="ed-rb-overwrite">${t('ed.rebuildOverwrite')}</button>
        <button class="btn primary" id="ed-rb-keep">${t('ed.rebuildKeep')}</button>
      </div>`, (modal, close) => {
        modal.querySelector('#ed-rb-cancel').onclick = () => finish(null);
        modal.querySelector('#ed-rb-overwrite').onclick = () => { close(); finish(false); };
        modal.querySelector('#ed-rb-keep').onclick = () => { close(); finish(true); };
        modal.parentElement.addEventListener('click', (e) => {
          if (e.target.classList.contains('modal-backdrop')) finish(null);
        });
      });
  });
}

async function edDoRender() {
  if (!ED.state || !edCanRender()) return;
  const segs = [];
  for (const c of ED.clips) {
    for (const p of c.parts) {
      if (p.on) segs.push({ uid: c.uid, in: Number(p.a.toFixed(3)), out: Number(p.b.toFixed(3)), on: true });
    }
  }
  const add = Array.from(ED.added);
  if (!segs.length && !add.length) { toast(t('ed.noScenesLeft'), 'warn'); return; }
  const savePrev = await edRebuildModal();
  if (savePrev === null) return;
  ED.renderMtime = (ED.state.output && ED.state.output.mtime) || 0;
  const v = edVideo();
  if (v) { try { v.pause(); v.removeAttribute('src'); v.load(); } catch (e) { /* ignore */ } }
  try {
    const res = await api('POST', `/api/batches/${ED.batchId}/editor/render`, { segments: segs, add, save_prev: savePrev });
    ED.state = { ...ED.state, rendering: true, stage: res.stage || '', stage_detail: res.stage_detail || '', progress: res.progress || 0, error: null, block_reason: res.block_reason, can_render: res.can_render, batch: res.batch || ED.state.batch };
    edShowRenderState(ED.state);
    edStartPoll();
  } catch (e) { toast(e.message, 'error'); }
}

async function edCancelRender() {
  if (!ED.batchId) return;
  try { await api('POST', `/api/batches/${ED.batchId}/cancel`); }
  catch (e) { toast(e.message, 'error'); }
}

function edIsFullscreen() {
  const wrap = $('.ed-video-wrap');
  return !!wrap && (document.fullscreenElement === wrap || wrap.classList.contains('ed-fs-fallback'));
}

function edSyncFullscreenUI() {
  const on = edIsFullscreen();
  ED.fullscreen = on;
  const btn = $('#ed-fullscreen');
  if (btn) {
    btn.innerHTML = ic(on ? 'compress' : 'expand');
    const label = t(on ? 'tip.edExitFullscreen' : 'tip.edFullscreen');
    btn.dataset.tip = label;
    btn.classList.toggle('active', on);
  }
}

function edExitFullscreen() {
  const wrap = $('.ed-video-wrap');
  if (wrap) wrap.classList.remove('ed-fs-fallback');
  if (document.fullscreenElement && document.exitFullscreen) {
    try {
      const p = document.exitFullscreen();
      if (p && p.catch) p.catch(() => {});
    } catch (e) { /* ignore */ }
  }
  edSyncFullscreenUI();
}

async function edToggleFullscreen() {
  if (route.name !== 'editor' || !ED.state) return;
  if (edIsFullscreen()) { edExitFullscreen(); return; }
  const wrap = $('.ed-video-wrap');
  if (!wrap) return;
  if (wrap.requestFullscreen && document.fullscreenEnabled) {
    try { await wrap.requestFullscreen(); }
    catch (e) { wrap.classList.add('ed-fs-fallback'); }
  } else {
    wrap.classList.add('ed-fs-fallback');
  }
  edSyncFullscreenUI();
}

function edKeyHandler(e) {
  if (route.name !== 'editor' || !ED.state) return;
  if (document.querySelector('.modal-backdrop')) return;
  const tag = (e.target && e.target.tagName || '').toLowerCase();
  if (tag === 'input' || tag === 'textarea' || tag === 'select' || (e.target && e.target.isContentEditable)) return;
  if (e.ctrlKey || e.metaKey) {
    if (!e.altKey && e.code === 'Backquote') { e.preventDefault(); edToggleFullscreen(); }
    else if (!e.altKey && e.code === 'KeyZ') { e.preventDefault(); if (e.shiftKey) edRedo(); else edUndo(); }
    else if (!e.altKey && e.code === 'KeyY') { e.preventDefault(); edRedo(); }
    return;
  }
  if (e.altKey) return;
  if (e.code === 'Escape') { edCloseMarksPop(); if (ED.fullscreen) edExitFullscreen(); return; }
  if (e.code === 'Space') { e.preventDefault(); edTogglePlay(); }
  else if (e.code === 'KeyS') { e.preventDefault(); edCutAtPlayhead(); }
  else if (e.code === 'Delete' || e.code === 'Backspace') {
    const sel = ED.selected || edPartAtTime(ED.playhead);
    if (sel) { e.preventDefault(); edPushUndo(); edTogglePart(sel.ci, sel.pi); }
  } else if (e.code === 'ArrowLeft') { e.preventDefault(); edJumpScene(-1); }
  else if (e.code === 'ArrowRight') { e.preventDefault(); edJumpScene(1); }
  else if (e.code === 'KeyJ') { e.preventDefault(); edStepSpeed(-1); }
  else if (e.code === 'KeyL') { e.preventDefault(); edStepSpeed(1); }
  else if (e.code === 'KeyM') { e.preventDefault(); edAddMarker(); }
}

function edBindShell() {
  const v = edVideo();
  if (v) {
    v.addEventListener('loadstart', () => {
      ED.videoLoading = true;
      ED.videoError = false;
      edUpdateLoadingUI();
    });
    v.addEventListener('loadeddata', () => {
      ED.videoLoading = false;
      ED.videoError = false;
      edUpdateLoadingUI();
    });
    v.addEventListener('error', () => {
      ED.videoLoading = false;
      ED.videoError = true;
      edUpdateLoadingUI();
    });
    v.addEventListener('play', () => {
      ED.playing = true;
      edSyncPlayBtn();
      if (!ED.raf) ED.raf = requestAnimationFrame(edFrameLoop);
    });
    v.addEventListener('loadedmetadata', () => {
      try { v.playbackRate = ED.speed; } catch (e) { /* ignore */ }
      try { if (v.currentTime < 0.01) v.currentTime = 0.04; } catch (e) { /* ignore */ }
    });
    v.addEventListener('pause', () => { ED.playing = false; edSyncPlayBtn(); edUpdatePlayhead(v.currentTime); });
    v.addEventListener('ended', () => { ED.playing = false; edSyncPlayBtn(); });
    v.addEventListener('timeupdate', () => { if (!ED.drag) edUpdatePlayhead(v.currentTime); });
    v.addEventListener('seeked', () => {
      if (ED.mode === 'draft') {
        const nt = edSkipTime(v.currentTime);
        if (nt !== null && nt > v.currentTime + 0.02 && nt < ED.total - 0.02) { try { v.currentTime = nt; } catch (e) { /* ignore */ } }
      }
      if (!ED.drag) edUpdatePlayhead(v.currentTime);
    });
  }
  const q = (id) => $('#' + id);
  if (q('ed-play')) q('ed-play').onclick = edTogglePlay;
  if (q('ed-prev')) q('ed-prev').onclick = () => edJumpScene(-1);
  if (q('ed-next')) q('ed-next').onclick = () => edJumpScene(1);
  if (q('ed-slower')) q('ed-slower').onclick = () => edStepSpeed(-1);
  if (q('ed-faster')) q('ed-faster').onclick = () => edStepSpeed(1);
  if (q('ed-speed')) q('ed-speed').onclick = () => edSetSpeed(1, true);
  if (q('ed-zin')) q('ed-zin').onclick = () => edZoomBy(1.5);
  if (q('ed-zout')) q('ed-zout').onclick = () => edZoomBy(1 / 1.5);
  if (q('ed-fit')) q('ed-fit').onclick = () => edFitZoom(true);
  if (q('ed-cut')) q('ed-cut').onclick = edCutAtPlayhead;
  if (q('ed-undo')) q('ed-undo').onclick = edUndo;
  if (q('ed-redo')) q('ed-redo').onclick = edRedo;
  if (q('ed-mark')) q('ed-mark').onclick = edAddMarker;
  if (q('ed-fullscreen')) q('ed-fullscreen').onclick = edToggleFullscreen;
  if (q('ed-marks-menu')) q('ed-marks-menu').onclick = (e) => { e.stopPropagation(); edToggleMarksPop(); };
  if (q('ed-marks-pop')) {
    q('ed-marks-pop').onclick = (e) => {
      const del = e.target.closest('[data-mdel]');
      if (del) {
        e.stopPropagation();
        const mid = del.dataset.mdel;
        ED.markers = ED.markers.filter((x) => x.id !== mid);
        edSaveMarkers();
        edRenderMarkers();
        edRenderMarksPopList();
        return;
      }
      const edit = e.target.closest('[data-medit]');
      if (edit) { edCloseMarksPop(); edOpenMarkerModal(edit.dataset.medit); return; }
      const row = e.target.closest('[data-mid]');
      if (row) {
        const m = ED.markers.find((x) => x.id === row.dataset.mid);
        edCloseMarksPop();
        if (m) edSeek(m.t + 0.01);
      }
    };
  }
  if (q('ed-toggle-part')) q('ed-toggle-part').onclick = () => {
    const sel = ED.selected || edPartAtTime(ED.playhead);
    if (!sel) return;
    edPushUndo();
    edTogglePart(sel.ci, sel.pi);
  };
  if (q('ed-reset')) q('ed-reset').onclick = () => {
    if (!ED.state || ED.state.rendering) return;
    edPushUndo();
    ED.clips = edModelFromState(ED.state);
    ED.added = new Set();
    ED.selected = null;
    edAfterChange();
    edSeek(0);
  };
  if (q('ed-render')) q('ed-render').onclick = edDoRender;
  if (q('ed-cancel')) q('ed-cancel').onclick = edCancelRender;
  if (q('ed-to-batch')) q('ed-to-batch').onclick = () => { if (ED.batchId) location.hash = '#/batch/' + ED.batchId; };
  const modeSeg = q('ed-mode');
  if (modeSeg) {
    modeSeg.onclick = (e) => {
      const btn = e.target.closest('button[data-mode]');
      if (!btn) return;
      ED.mode = btn.dataset.mode === 'draft' ? 'draft' : 'final';
      edSyncModeUI();
      const vv = edVideo();
      if (vv && ED.mode === 'draft' && !vv.paused) {
        const nt = edSkipTime(vv.currentTime);
        if (nt === null) vv.pause();
        else if (nt > vv.currentTime + 0.02) { try { vv.currentTime = Math.min(nt, ED.total - 0.05); } catch (er) { /* ignore */ } }
      }
    };
  }
  const rulerMarks = q('ed-ruler-marks');
  if (rulerMarks) {
    rulerMarks.addEventListener('click', (e) => {
      const pin = e.target.closest('.ed-mark-pin');
      if (pin) { e.stopPropagation(); edOpenMarkerModal(pin.dataset.mid); }
    });
  }
  const sc = q('ed-tl-scroll');
  if (sc) {
    sc.addEventListener('scroll', () => { edDrawWave(); hideTip(); });
    sc.addEventListener('wheel', (e) => {
      if (e.ctrlKey) {
        e.preventDefault();
        const rect = sc.getBoundingClientRect();
        const mx = e.clientX - rect.left;
        const anchorT = (sc.scrollLeft + mx) / ED.pps;
        const np = Math.max(edMinPps(), Math.min(edMaxPps(), ED.pps * (e.deltaY < 0 ? 1.25 : 0.8)));
        if (Math.abs(np - ED.pps) < 1e-6) return;
        ED.pps = np;
        edRenderTimeline();
        sc.scrollLeft = Math.max(0, anchorT * np - mx);
        edDrawWave();
      } else if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) {
        e.preventDefault();
        sc.scrollLeft += e.deltaY;
      }
    }, { passive: false });
    const timeAt = (e) => {
      const inner = q('ed-tl-inner');
      if (!inner) return 0;
      const r = inner.getBoundingClientRect();
      return Math.max(0, Math.min(ED.total - 0.02, (e.clientX - r.left) / ED.pps));
    };
    const onMove = (e) => {
      if (!ED.drag) return;
      if (!ED.drag.moved && Math.abs(e.clientX - ED.drag.x0) < 3) return;
      ED.drag.moved = true;
      edSeek(timeAt(e));
    };
    const onUp = () => {
      ED.drag = null;
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
    };
    sc.addEventListener('mousedown', (e) => {
      if (e.button !== 0) return;
      if (e.target.closest('.ed-mark-pin')) return;
      const cutEl = e.target.closest('.ed-cut');
      const t = cutEl ? (parseFloat(cutEl.dataset.t) || 0) : timeAt(e);
      const at = edPartAtTime(t);
      if (at) { ED.selected = at; edUpdateSelectionUI(); }
      edSeek(t);
      ED.drag = { x0: e.clientX, moved: false };
      window.addEventListener('mousemove', onMove);
      window.addEventListener('mouseup', onUp);
    });
    sc.addEventListener('dblclick', (e) => {
      if (e.target.closest('.ed-mark-pin')) return;
      const pb = e.target.closest('.ed-pblock');
      if (!pb) return;
      e.preventDefault();
      edPushUndo();
      edTogglePart(parseInt(pb.dataset.ci, 10), parseInt(pb.dataset.pi, 10));
    });
  }
  ED.keyHandler = edKeyHandler;
  document.addEventListener('keydown', ED.keyHandler);
  ED.fsHandler = () => edSyncFullscreenUI();
  document.addEventListener('fullscreenchange', ED.fsHandler);
  edSyncFullscreenUI();
  ED.resizeHandler = () => {
    if (route.name !== 'editor' || !ED.state) return;
    if (ED.pps < edMinPps() - 1e-6) edFitZoom(true);
    else edDrawWave();
  };
  window.addEventListener('resize', ED.resizeHandler);
}

function edLeave() {
  edStopPoll();
  if (ED.fullscreen || document.fullscreenElement || (document.querySelector('.ed-video-wrap.ed-fs-fallback'))) edExitFullscreen();
  if (ED.fsHandler) { document.removeEventListener('fullscreenchange', ED.fsHandler); ED.fsHandler = null; }
  ED.fullscreen = false;
  ED.waveLoadId++;
  ED.waveLoading = false;
  ED.waveError = false;
  ED.videoLoading = false;
  ED.videoError = false;
  edCloseMarksPop();
  clearTimeout(ED._speedHudT);
  if (ED.raf) { cancelAnimationFrame(ED.raf); ED.raf = null; }
  ED.playing = false;
  ED.busy = false;
  ED.drag = null;
  if (ED.keyHandler) { document.removeEventListener('keydown', ED.keyHandler); ED.keyHandler = null; }
  if (ED.resizeHandler) { window.removeEventListener('resize', ED.resizeHandler); ED.resizeHandler = null; }
  const v = edVideo();
  if (v) {
    try { v.pause(); v.removeAttribute('src'); v.load(); } catch (e) { /* ignore */ }
  }
  ED.state = null;
}

async function renderEditor(batchId) {
  let batches = [];
  try {
    const data = await api('GET', '/api/batches');
    batches = (data.batches || []).filter((b) => b.output_size);
  } catch (e) { batches = []; }
  ED.batches = batches;
  const items = batches.map((b) => ({ value: String(b.id), label: b.name || ('#' + b.id), hint: b.output_duration ? fmtDur(b.output_duration) : '' }));
  let bid = batchId;
  if (!bid || !batches.some((b) => b.id === bid)) {
    bid = (ED.batchId && batches.some((b) => b.id === ED.batchId)) ? ED.batchId : (batches.length ? batches[0].id : null);
  }
  const hasAny = !!bid && batches.length > 0;
  mount(`<div class="page view editor-page">
    <div class="ed-top">
      <h1 class="page-title">${t('ed.title')}</h1>
      <div class="ed-pick" data-tip="${esc(t('tip.edPick'))}">${hasAny ? `<span class="ed-pick-label">${t('ed.pick')}</span>${ddButton('ed-bid')}` : ''}</div>
      <span class="flex1"></span>
      ${hasAny ? `<button class="btn ghost sm" id="ed-to-batch">${ic('chevronLeft', 14)}${t('ed.toBatch')}</button>` : ''}
    </div>
    ${hasAny ? `<div id="ed-main">
      <div class="ed-stage">
        <div class="ed-player-col">
          <div class="ed-video-wrap"><video id="ed-video" playsinline preload="metadata"></video><div class="ed-video-loading hidden" id="ed-video-loading" role="status" aria-live="polite"><span class="ed-loading-spinner"></span><span id="ed-video-loading-text"></span></div><div class="ed-speed-hud hidden" id="ed-speed-hud"></div></div>
          <div class="ed-controls">
            <button class="icon-btn" id="ed-prev" data-tip="${esc(t('ed.prev'))}">${ic('skipBack')}</button>
            <button class="btn primary sm ed-play" id="ed-play" data-tip="${esc(t('ed.play'))}">${ic('play', 15)}</button>
            <button class="icon-btn" id="ed-next" data-tip="${esc(t('ed.next'))}">${ic('skipFwd')}</button>
            <div class="ed-speed-group" data-tip="${esc(t('ed.speedReset'))}">
              <button type="button" class="ed-sp-step" id="ed-slower" data-tip="${esc(t('ed.speedSlower'))}">J</button>
              <button type="button" class="ed-sp-val" id="ed-speed" data-tip="${esc(t('ed.speedReset'))}">1x</button>
              <button type="button" class="ed-sp-step" id="ed-faster" data-tip="${esc(t('ed.speedFaster'))}">L</button>
            </div>
            <span class="ed-time mono" id="ed-time">0:00 / 0:00</span>
            <button class="icon-btn" id="ed-fullscreen" data-tip="${esc(t('tip.edFullscreen'))}">${ic('expand')}</button>
            <span class="flex1"></span>
            <div class="seg" id="ed-mode" data-tip="${esc(t('tip.edMode'))}"><button type="button" data-mode="final">${t('ed.modeFinal')}</button><button type="button" data-mode="draft">${t('ed.modeDraft')}</button></div>
          </div>
        </div>
        <div class="ed-list-col" id="ed-list"></div>
      </div>
      <div class="ed-tl-panel">
        <div class="ed-tl-bar">
          <button class="icon-btn" id="ed-undo" data-tip="${esc(t('ed.undo'))}">${ic('undo')}</button>
          <button class="icon-btn" id="ed-redo" data-tip="${esc(t('ed.redo'))}">${ic('redo')}</button>
          <span class="ed-bar-sep"></span>
          <button class="icon-btn" id="ed-zout" data-tip="${esc(t('ed.zoomOut'))}">${ic('zoomOut')}</button>
          <button class="icon-btn" id="ed-zin" data-tip="${esc(t('ed.zoomIn'))}">${ic('zoomIn')}</button>
          <button class="btn ghost sm" id="ed-fit" data-tip="${esc(t('ed.fit'))}">${t('ed.fit')}</button>
          <button class="btn ghost sm" id="ed-cut" data-tip="${esc(t('tip.edCut'))}">${ic('scissors', 13)}${t('ed.cutBtn')}</button>
          <button class="btn ghost sm" id="ed-toggle-part" data-tip="${esc(t('ed.togglePart'))}">${ic('eyeOff', 13)}${t('ed.togglePart')}</button>
          <button class="btn ghost sm" id="ed-mark" data-tip="${esc(t('tip.edMark'))}">${ic('flag', 13)}${t('ed.markBtn')}</button>
          <div class="ed-marks-wrap">
            <button type="button" class="btn ghost sm" id="ed-marks-menu" data-tip="${esc(t('tip.edMarks'))}">${t('ed.markShort')} ▾</button>
            <div class="ed-marks-pop hidden" id="ed-marks-pop"></div>
          </div>
          <span class="flex1"></span>
          <button class="btn ghost sm" id="ed-reset" data-tip="${esc(t('tip.edReset'))}">${ic('resetCcw', 13)}${t('ed.reset')}</button>
        </div>
        <div class="ed-tl-wrap" id="ed-tl-wrap">
          <div class="ed-tl-scroll" id="ed-tl-scroll">
            <div class="ed-tl-inner" id="ed-tl-inner">
              <div class="ed-ruler" id="ed-ruler"></div>
              <div class="ed-markers-lines" id="ed-markers-lines"></div>
              <div class="ed-blocks" id="ed-blocks"></div>
              <div class="ed-cuts" id="ed-cuts"></div>
              <div class="ed-add-layer" id="ed-add-layer"></div>
              <div class="ed-playhead" id="ed-playhead"></div>
              <div class="ed-ruler-marks" id="ed-ruler-marks"></div>
            </div>
          </div>
          <canvas id="ed-wave" class="ed-wave-canvas"></canvas>
          <div class="ed-wave-loading hidden" id="ed-wave-loading" role="status" aria-live="polite"><span class="ed-loading-spinner"></span><span id="ed-wave-loading-text"></span></div>
        </div>
        <div class="ed-hint">${t('ed.hint')}</div>
      </div>
      <div class="ed-bottom">
        <div class="ed-stats" id="ed-stats"></div>
        <span class="flex1"></span>
        <div class="ed-note hidden" id="ed-note"></div>
        <button class="btn ghost hidden" id="ed-cancel">${t('ed.cancel')}</button>
        <button class="btn primary" id="ed-render" data-tip="${esc(t('tip.edRender'))}">${ic('film', 15)}<span id="ed-render-txt">${t('ed.render')}</span></button>
      </div>
      <div class="ed-render-bar hidden" id="ed-render-bar">
        <div class="ed-render-top"><span id="ed-render-stage"></span><span class="pct" id="ed-render-pct"></span></div>
        <div class="bar big"><div class="fill" id="ed-render-fill"></div></div>
      </div>
    </div>` : `<div class="empty">${ic('scissors', 26)}<div class="empty-title">${t('ed.empty')}</div><div class="empty-hint">${t('ed.emptyHint')}</div></div>`}
  </div>`);

  if (!hasAny) { ED.batchId = null; return; }
  ED.batchId = bid;
  ddSet('ed-bid', { items, value: String(bid), searchable: items.length > 6, onChange: (v) => { location.hash = '#/editor/' + v; } });
  ddBind('ed-bid');
  edBindShell();
  edSyncModeUI();
  try {
    const st = await api('GET', `/api/batches/${bid}/editor`);
    if (route.name !== 'editor' || ED.batchId !== bid) return;
    edApplyState(st);
  } catch (e) {
    edSetNote(e.message, 'err');
  }
}

// ---------- drop from explorer ----------

window.NR = {
  state: () => bs,
  poll: pollBatch,
  ed: () => (ED.state ? {
    batchId: ED.batchId,
    clips: ED.clips.map((c) => ({ i: c.i, uid: c.uid, start: c.final_start, dur: c.duration, title: c.title, on: edClipOn(c), parts: c.parts.map((p) => ({ a: p.a, b: p.b, on: p.on })) })),
    added: Array.from(ED.added), mode: ED.mode, pps: ED.pps, playhead: ED.playhead, total: ED.total, selected: ED.selected,
    wave: !!(ED.wave && ED.wave.peaks && ED.wave.peaks.length), waveLoading: ED.waveLoading,
    speed: ED.speed, fullscreen: ED.fullscreen, undoN: ED.undoStack.length, redoN: ED.redoStack.length,
    markers: ED.markers.map((m) => ({ id: m.id, t: m.t, label: m.label, color: m.color })),
    cuts: ED.cutEls.length, addedBlocks: document.querySelectorAll('#ed-add-layer .ed-add-block').length,
    rendering: !!(ED.state && ED.state.rendering), note: ($('#ed-note') || {}).textContent || '',
    stats: ($('#ed-stats') || {}).textContent || '',
  } : null),
  onFilesDropped: async (paths) => {
    dragDepth = 0;
    showDropOverlay(false);
    if (!paths || !paths.length) return;
    const orderedPaths = paths.slice().reverse();
    if (route.name === 'batch' && bs) {
      await addFiles(orderedPaths);
      return;
    }
    try {
      const res = await api('POST', '/api/batches', { name: '' });
      const st = await api('POST', `/api/batches/${res.id}/files`, { paths: orderedPaths });
      if (st.skipped && st.skipped.length) {
        toast(t('toast.skipped', { list: st.skipped.map((s) => `${String(s.path).split(/[\\/]/).pop()} · ${translateSkip(s.reason)}`).join('; ') }), 'warn');
      }
      location.hash = '#/batch/' + res.id;
    } catch (e) { toast(e.message, 'error'); }
  },
};
