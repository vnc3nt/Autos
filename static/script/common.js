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
    return el(`span.car-image${size && `.${size}`}`, { '--car-color': car.color },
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

    const fuelButton = event.target.closest('[data-fuel] button');
    if (fuelButton) setFuel(fuelButton.closest('[data-fuel]'), fuelButton.dataset.low === 'true');
});

function showFuel(container, low) {
    container.querySelectorAll('button').forEach((button) => {
        button.setAttribute('aria-pressed', String((button.dataset.low === 'true') === low));
    });
}

// Tankstatus: wird beim Umschalten sofort gespeichert
async function setFuel(container, low) {
    showFuel(container, low);
    const form = new FormData();
    form.set('fuel_low', low);
    try {
        await api('PATCH', `/api/cars/${container.dataset.carId}`, form);
        showToast(t('saved'));
        container.dispatchEvent(new CustomEvent('fuelchange', { bubbles: true, detail: low }));
    } catch (error) {
        showFuel(container, !low);
        showToast(error.message, true);
    }
}

document.getElementById('household-form')?.addEventListener('submit', (event) => {
    event.preventDefault();
    const form = event.target;
    runAction(form.querySelector('[type="submit"]'), async () => {
        const household = await api('POST', '/api/households', { name: form.elements.name.value });
        window.location.assign(`/households/${household.id}`);
    });
});

/* ---------- Bild auswählen: quadratisch zuschneiden und vor dem Hochladen verkleinern ---------- */

async function shrinkImage(file, size) {
    const image = new Image();
    image.src = URL.createObjectURL(file);
    try {
        await image.decode();
        const side = Math.min(image.naturalWidth, image.naturalHeight);
        const canvas = document.createElement('canvas');
        canvas.width = canvas.height = Math.min(size, side);
        const context = canvas.getContext('2d');
        context.fillStyle = 'white'; // durchsichtige Stellen; JPEG kennt keine Transparenz
        context.fillRect(0, 0, canvas.width, canvas.height);
        context.drawImage(image, (image.naturalWidth - side) / 2, (image.naturalHeight - side) / 2,
            side, side, 0, 0, canvas.width, canvas.height);
        const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.9));
        return new File([blob], 'image.jpg', { type: 'image/jpeg' });
    } finally {
        URL.revokeObjectURL(image.src);
    }
}

function showPickedImage(picker, url) {
    const preview = picker.querySelector('[data-image-preview]');
    preview.hidden = !url;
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
            const small = await shrinkImage(file, Number(input.dataset.size));
            const transfer = new DataTransfer();
            transfer.items.add(small);
            input.files = transfer.files; // das Formular schickt das verkleinerte Bild
            removed.value = 'false';
            showPickedImage(picker, URL.createObjectURL(small));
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
