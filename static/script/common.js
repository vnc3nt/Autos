// Hilfen für alle Seiten: Texte, Serveraufrufe, Elemente, Meldungen, Datum und Uhrzeit.

const translations = JSON.parse(document.getElementById('translations').textContent);
const pageLanguage = document.documentElement.lang;

function t(key, values = {}) {
    const text = translations[`js.${key}`] ?? key;
    return text.replace(/\{(\w+)\}/g, (match, name) => values[name] ?? match);
}

// Wirft bei jedem Fehler einen Error mit einer Meldung, die man anzeigen kann.
async function api(method, url, body) {
    const headers = {
        'X-CSRFToken': document.querySelector('meta[name="csrf-token"]').content,
        'X-Requested-With': 'fetch',
    };
    if (body && !(body instanceof FormData)) {
        headers['Content-Type'] = 'application/json';
        body = JSON.stringify(body);
    }
    let response;
    try {
        response = await fetch(url, { method, headers, body });
    } catch {
        throw new Error(t('error.offline'));
    }
    if (response.status === 401) {
        window.location.assign('/login');
        throw new Error(t('error.session'));
    }
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
        const error = new Error(response.status < 500 && data.message || t('error.generic'));
        error.status = response.status;
        throw error;
    }
    return data;
}

// Führt eine Aktion aus und sperrt den Button so lange. Fehler erscheinen als Meldung.
async function runAction(button, action) {
    if (button?.disabled) return;
    if (button) button.disabled = true;
    try {
        await action();
    } catch (error) {
        showToast(error.message, true);
    } finally {
        if (button) button.disabled = false;
    }
}

function el(tag, options = {}, ...children) {
    const [name, ...classes] = tag.split('.');
    const node = document.createElement(name || 'div');
    if (classes.length) node.className = classes.join(' ');
    for (const [key, value] of Object.entries(options)) {
        if (value === null || value === undefined || value === false) continue;
        if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
        else if (key.startsWith('--')) node.style.setProperty(key, value);
        else node.setAttribute(key, value === true ? '' : value);
    }
    node.append(...children.filter((child) => child !== null && child !== undefined && child !== false));
    return node;
}

function icon(name, solid = false) {
    const namespace = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(namespace, 'svg');
    if (solid) svg.setAttribute('class', 'is-solid');
    svg.setAttribute('aria-hidden', 'true');
    const use = document.createElementNS(namespace, 'use');
    use.setAttribute('href', `#icon-${name}`);
    svg.append(use);
    return svg;
}

function carImage(car, size = '') {
    return el(`span.car-image${size && `.${size}`}${car.cutout ? '.is-cutout' : ''}`, { '--car-color': car.color },
        car.image ? el('img', { src: car.image, alt: '' }) : icon('car', true));
}

function avatar(name, image, size = '') {
    return el(`span.avatar${size && `.${size}`}`, { 'aria-hidden': 'true' },
        name.slice(0, 1).toUpperCase(), image && el('img', { src: image, alt: '' }));
}

// Kann ein Bild nicht geladen werden, bleibt der Anfangsbuchstabe sichtbar
document.addEventListener('error', (event) => {
    if (event.target.matches?.('.avatar img')) event.target.hidden = true;
}, true);

let toastTimer;
function showToast(message, isError = false) {
    const toast = document.getElementById('toast');
    if (toast.matches(':popover-open')) toast.hidePopover();
    toast.textContent = message;
    toast.classList.toggle('is-error', isError);
    toast.showPopover(); // zuletzt geöffnet, liegt daher auch über Dialogen
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.matches(':popover-open') && toast.hidePopover(), isError ? 5000 : 2500);
}

// Meldung, die nach dem Neuladen der Seite erscheint
function toastAfterReload(message) {
    sessionStorage.setItem('toast', message);
}

document.addEventListener('DOMContentLoaded', () => {
    const message = sessionStorage.getItem('toast');
    if (message) {
        sessionStorage.removeItem('toast');
        showToast(message);
    }
});

/* ---------- Datum und Uhrzeit ----------
   Tage sind Texte 'YYYY-MM-DD', Zeitpunkte 'YYYY-MM-DDTHH:MM' in der Zeitzone der App.
   So lassen sie sich direkt vergleichen, egal welche Zeitzone das Gerät hat. */

function nowIn(timezone) {
    return new Date().toLocaleString('sv-SE', { timeZone: timezone, dateStyle: 'short', timeStyle: 'short' }).replace(' ', 'T');
}

const asUtc = (value) => new Date(value.length === 10 ? `${value}T00:00Z` : `${value}Z`);
const dayOf = (moment) => moment.slice(0, 10);
const timeOf = (moment) => moment.slice(11, 16);
const addMinutes = (moment, minutes) => new Date(asUtc(moment).getTime() + minutes * 60000).toISOString().slice(0, 16);
const addDays = (day, days) => new Date(asUtc(day).getTime() + days * 86400000).toISOString().slice(0, 10);
const minutesBetween = (from, to) => Math.round((asUtc(to) - asUtc(from)) / 60000);
// Letzter belegter Tag: Ein Ende um 0:00 Uhr zählt noch zum Vortag
const lastDay = (end) => dayOf(addMinutes(end, -1));

function formatDay(day, options) {
    return asUtc(day).toLocaleDateString(pageLanguage === 'en' ? 'en-GB' : 'de-DE', { timeZone: 'UTC', ...options });
}

function dayLabel(day, today, short = false) {
    if (day === today) return t('today');
    if (day === addDays(today, 1)) return t('tomorrow');
    if (day === addDays(today, -1)) return t('yesterday');
    if (short) return `${formatDay(day, { weekday: 'short' })} ${formatDay(day, { day: 'numeric' })}`;
    const year = day.slice(0, 4) === today.slice(0, 4) ? {} : { year: '2-digit' };
    return formatDay(day, { weekday: 'short', day: '2-digit', month: '2-digit', ...year });
}

// '17:00–18:00' oder mit Tagen, wenn die Reservierung nicht ganz an einem Tag liegt
function rangeLabel({ start, end }, today, alwaysDay = false) {
    const sameDay = dayOf(start) === lastDay(end);
    if (sameDay) {
        const prefix = alwaysDay ? `${dayLabel(dayOf(start), today)}, ` : '';
        return `${prefix}${timeOf(start)}–${timeOf(end)}`;
    }
    return `${dayLabel(dayOf(start), today)} ${timeOf(start)} – ${dayLabel(dayOf(end), today)} ${timeOf(end)}`;
}

/* ---------- Verhalten, das auf mehreren Seiten vorkommt ---------- */

// Safari auf dem iPhone zeigt gedrückte Knöpfe (:active) nur, wenn die Seite auf Berührungen hört
document.addEventListener('touchstart', () => {}, { passive: true });

document.addEventListener('click', (event) => {
    const opener = event.target.closest('[data-open]');
    if (opener) {
        opener.closest('[popover]')?.hidePopover();
        document.getElementById(opener.dataset.open).showModal();
        return;
    }
    if (event.target.closest('[data-close]')) {
        event.target.closest('dialog').close();
        return;
    }

    const language = event.target.closest('[data-lang-value]');
    if (language) {
        runAction(language, async () => {
            await api('POST', '/set-language', { language: language.dataset.langValue });
            window.location.reload();
        });
        return;
    }

    const fuelButton = event.target.closest('[data-fuel]');
    if (fuelButton) toggleFuel(fuelButton);
});

// Tankstatus: Antippen speichert sofort
function toggleFuel(button) {
    const low = button.getAttribute('aria-pressed') !== 'true';
    runAction(button, async () => {
        const form = new FormData();
        form.set('fuel_low', low);
        await api('PATCH', `/api/cars/${button.dataset.carId}`, form);
        button.setAttribute('aria-pressed', String(low));
        showToast(t(low ? 'fuel_low' : 'fuel_ok'));
        button.dispatchEvent(new CustomEvent('fuelchange', { bubbles: true, detail: low }));
    });
}

document.getElementById('household-form')?.addEventListener('submit', (event) => {
    event.preventDefault();
    const form = event.target;
    runAction(form.querySelector('[type="submit"]'), async () => {
        const household = await api('POST', '/api/households', { name: form.elements.name.value });
        window.location.assign(`/households/${household.id}`);
    });
});

/* ---------- Bild auswählen: zuschneiden und vor dem Hochladen verkleinern ---------- */

const CUTOUT_MIN_SHARE = 0.01; // ab diesem Anteil durchsichtiger Pixel; auch in utils/images.py

// Sichtbarer Ausschnitt eines freigestellten Bilds oder null, wenn es einen Hintergrund hat
function cutoutBox(image) {
    const scale = Math.min(1, 400 / Math.max(image.naturalWidth, image.naturalHeight));
    const canvas = document.createElement('canvas');
    const width = canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
    const height = canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
    const context = canvas.getContext('2d');
    context.drawImage(image, 0, 0, width, height);
    const { data } = context.getImageData(0, 0, width, height);
    let [left, top, right, bottom, clear] = [width, height, 0, 0, 0];
    for (let y = 0; y < height; y += 1) {
        for (let x = 0; x < width; x += 1) {
            if (data[(y * width + x) * 4 + 3] < 16) {
                clear += 1;
            } else {
                left = Math.min(left, x);
                right = Math.max(right, x + 1);
                top = Math.min(top, y);
                bottom = Math.max(bottom, y + 1);
            }
        }
    }
    if (right === 0 || clear < CUTOUT_MIN_SHARE * width * height) return null;
    return { x: left / scale, y: top / scale, width: (right - left) / scale, height: (bottom - top) / scale };
}

async function shrinkImage(file, size, allowCutout) {
    const image = new Image();
    image.src = URL.createObjectURL(file);
    try {
        await image.decode();
        const side = Math.min(image.naturalWidth, image.naturalHeight);
        const cutout = allowCutout ? cutoutBox(image) : null;
        const box = cutout ?? {
            x: (image.naturalWidth - side) / 2, y: (image.naturalHeight - side) / 2, width: side, height: side,
        };
        const scale = Math.min(1, size / Math.max(box.width, box.height));
        const canvas = document.createElement('canvas');
        canvas.width = Math.max(1, Math.round(box.width * scale));
        canvas.height = Math.max(1, Math.round(box.height * scale));
        const context = canvas.getContext('2d');
        if (!cutout) {
            context.fillStyle = 'white'; // durchsichtige Stellen; JPEG kennt keine Transparenz
            context.fillRect(0, 0, canvas.width, canvas.height);
        }
        context.drawImage(image, box.x, box.y, box.width, box.height, 0, 0, canvas.width, canvas.height);
        const type = cutout ? 'image/png' : 'image/jpeg';
        const blob = await new Promise((resolve) => canvas.toBlob(resolve, type, 0.9));
        return { file: new File([blob], cutout ? 'image.png' : 'image.jpg', { type }), cutout: Boolean(cutout) };
    } finally {
        URL.revokeObjectURL(image.src);
    }
}

function showPickedImage(picker, url, cutout = false) {
    const preview = picker.querySelector('[data-image-preview]');
    preview.hidden = !url;
    preview.parentElement.classList.toggle('is-cutout', Boolean(url) && cutout);
    if (url) preview.src = url;
    else preview.removeAttribute('src');
    picker.querySelector('[data-image-remove]').hidden = !url;
}

document.querySelectorAll('[data-image-picker]').forEach((picker) => {
    const input = picker.querySelector('[data-image-input]');
    const removed = picker.querySelector('[name="remove_image"]');
    input.addEventListener('change', async () => {
        const [file] = input.files;
        if (!file) return;
        try {
            const small = await shrinkImage(file, Number(input.dataset.size), 'cutout' in input.dataset);
            const transfer = new DataTransfer();
            transfer.items.add(small.file);
            input.files = transfer.files; // das Formular schickt das verkleinerte Bild
            removed.value = 'false';
            showPickedImage(picker, URL.createObjectURL(small.file), small.cutout);
        } catch {
            input.value = '';
            showToast(t('error.image'), true);
        }
    });
    picker.querySelector('[data-image-remove]').addEventListener('click', () => {
        input.value = '';
        removed.value = 'true';
        showPickedImage(picker, null);
    });
});
