// Kalenderfenster. pickDay() liefert den gewählten Tag oder null, wenn es geschlossen wird.

const calendar = {
    dialog: document.getElementById('calendar'),
    title: document.getElementById('calendar-title'),
    grid: document.getElementById('calendar-grid'),
    month: null,
    options: null,
    picked: null,
};

function pickDay(options) {
    calendar.options = options; // { value, today, min?, isBooked? }
    calendar.month = options.value.slice(0, 7);
    calendar.picked = null;
    renderCalendar();
    document.getElementById('calendar-today').hidden = Boolean(options.min && options.min > options.today);
    calendar.dialog.showModal();
    return new Promise((resolve) => {
        calendar.dialog.addEventListener('close', () => resolve(calendar.picked), { once: true });
    });
}

function renderCalendar() {
    const { value, today, min, isBooked } = calendar.options;
    const first = `${calendar.month}-01`;
    calendar.title.textContent = formatDay(first, { month: 'long', year: 'numeric' });
    const offset = (asUtc(first).getUTCDay() + 6) % 7; // Montag zuerst
    const monday = addDays(first, -offset);
    const cells = Array.from({ length: 7 }, (_, index) =>
        el('span.calendar-weekday', { 'aria-hidden': 'true' }, formatDay(addDays(monday, index), { weekday: 'short' })));
    for (let i = 0; i < offset; i++) cells.push(el('span'));
    for (let day = first; day.startsWith(calendar.month); day = addDays(day, 1)) {
        const button = el('button.calendar-day', {
            type: 'button',
            disabled: Boolean(min && day < min),
            'aria-pressed': String(day === value),
            'aria-label': formatDay(day, { weekday: 'long', day: 'numeric', month: 'long' }),
            onclick: () => closeCalendar(day),
        }, String(Number(day.slice(8))));
        button.classList.toggle('is-today', day === today);
        button.classList.toggle('is-booked', Boolean(isBooked?.(day)));
        cells.push(button);
    }
    calendar.grid.replaceChildren(...cells);
}

function closeCalendar(day) {
    calendar.picked = day;
    calendar.dialog.close();
}

function shiftMonth(step) {
    const date = asUtc(`${calendar.month}-01`);
    date.setUTCMonth(date.getUTCMonth() + step);
    calendar.month = date.toISOString().slice(0, 7);
    renderCalendar();
}

document.getElementById('calendar-prev').addEventListener('click', () => shiftMonth(-1));
document.getElementById('calendar-next').addEventListener('click', () => shiftMonth(1));
document.getElementById('calendar-today').addEventListener('click', () => closeCalendar(calendar.options.today));
