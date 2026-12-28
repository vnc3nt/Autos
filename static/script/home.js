// Hauptansicht: Tage mit Autos, Reservierungsfenster und laufende Reservierung.

const byId = (id) => document.getElementById(id);
const REFRESH_SECONDS = 60;

let state = JSON.parse(byId('state').textContent);
const now = () => nowIn(state.timezone);
const today = () => dayOf(now());

const params = new URLSearchParams(window.location.search);
let day = /^\d{4}-\d{2}-\d{2}$/.test(params.get('day')) ? params.get('day') : today();
let shownToday = today(); // um Mitternacht springt die Ansicht mit

const allCars = () => state.households.flatMap((household) => household.cars);
const findCar = (id) => allCars().find((car) => car.id === id);
const bookingsOf = (carId) => state.reservations.filter((entry) => entry.car_id === carId);
const nameOf = (entry) => (entry.mine ? t('you') : entry.user);
const onDays = (entry, first, last) => dayOf(entry.start) <= last && lastDay(entry.end) >= first;

/* ---------- Daten abgleichen ---------- */

async function refresh() {
    state = await api('GET', `/api/state?day=${day}`);
    render();
}

async function refreshQuietly() {
    if (document.visibilityState !== 'visible') return;
    try {
        await refresh();
    } catch {
        render(); // offline: wenigstens die Uhrzeit weiterführen
    }
}

setInterval(refreshQuietly, REFRESH_SECONDS * 1000);
document.addEventListener('visibilitychange', refreshQuietly);
// Zurück-Taste: Der Browser zeigt die alte Seite aus dem Speicher
window.addEventListener('pageshow', (event) => event.persisted && refreshQuietly());

/* ---------- Liste der Autos ---------- */

// Was an einem Tag über ein Auto zu sagen ist; heute zählt nur noch, was nicht vorbei ist
function carStatus(car, shownDay) {
    const moment = now();
    const isToday = shownDay === dayOf(moment);
    const entries = bookingsOf(car.id).filter((entry) =>
        onDays(entry, shownDay, shownDay) && (!isToday || entry.end > moment));
    if (!entries.length) return { label: t('free'), free: true };

    const [entry] = entries;
    const running = isToday && entry.start <= moment;
    const startsHere = dayOf(entry.start) === shownDay;
    const endsHere = lastDay(entry.end) === shownDay;
    let info;
    if (running) info = t('until', { time: endsHere ? timeOf(entry.end) : `${dayLabel(dayOf(entry.end), today())} ${timeOf(entry.end)}` });
    else if (startsHere && endsHere && !isToday) info = rangeLabel(entry, today());
    else if (startsHere) info = t('from', { time: timeOf(entry.start) });
    else if (endsHere) info = t('until', { time: timeOf(entry.end) });
    else info = t('all_day');
    const more = entries.length > 1 ? ` ${t('more_bookings', { count: entries.length - 1 })}` : '';
    return { label: t(running ? 'taken' : 'booked'), free: false, info: `${nameOf(entry)} · ${info}${more}` };
}

function carRow(car, shownDay) {
    const status = carStatus(car, shownDay);
    return el('a.car-row', { href: `/cars/${car.id}?day=${shownDay}`, draggable: 'false' },
        carImage(car),
        el('span.car-row-text', {},
            el('span.car-row-name', {}, car.name),
            status.info && el('span.car-row-info', {}, status.info)),
        car.fuel_low && el('span.car-row-fuel', { title: t('fuel_low') }, icon('fuel', true), el('span.sr-only', {}, t('fuel_low'))),
        el(`span.tag.${status.free ? 'tag-free' : 'tag-taken'}`, {}, status.label));
}

function emptyState(name, action) {
    return el('div.empty', {}, el('h2', {}, t(`${name}_title`)), el('p.muted', {}, t(`${name}_text`)), action);
}

function dayContent(shownDay) {
    if (!state.has_households) {
        return [emptyState('empty', el('button.btn.btn-primary', { type: 'button', 'data-open': 'household-dialog' }, t('empty_action')))];
    }
    if (!state.households.length) {
        return [emptyState('hidden', el('a.btn', { href: '/profile' }, t('hidden_action')))];
    }
    return state.households.map((household) => el('section.household', {},
        state.households.length > 1 && el('h2.household-name', {}, household.name),
        household.cars.length
            ? el('div.car-list', {}, ...household.cars.map((car) => carRow(car, shownDay)))
            : el('div.empty', {},
                el('p.muted', {}, t('no_cars')),
                el('button.btn', { type: 'button', onclick: () => addCar(household.id) }, t('add_car')))));
}

function renderDays() {
    [...byId('days-track').children].forEach((page, index) => {
        page.replaceChildren(...dayContent(addDays(day, index - 1)));
    });
    byId('day-label').textContent = dayLabel(day, today());
    byId('day-prev').textContent = dayLabel(addDays(day, -1), today(), true);
    byId('day-next').textContent = dayLabel(addDays(day, 1), today(), true);
}

function render() {
    if (shownToday !== today()) {
        if (day === shownToday) day = today();
        shownToday = today();
    }
    if (!swipe?.active) renderDays();
    renderRunning();
    renderBooking();
}

/* ---------- Tag wechseln: Kalender, Tippen, Wischen, Pfeiltasten ---------- */

function showDay(newDay) {
    day = newDay;
    byId('day-main').scrollTop = 0;
    const url = new URL(window.location);
    url.search = day === today() ? '' : `?day=${day}`;
    history.replaceState(null, '', url);
    followShownDay();
    render();
    // Ältere Tage sind noch nicht geladen
    if (day <= state.since) refresh().catch((error) => showToast(error.message, true));
}

const track = byId('days-track');
let swipe = null;
let settling = false;

function slide(step) {
    if (settling) return;
    settling = true;
    track.classList.add('is-settling');
    track.style.setProperty('--drag', `${-step * track.offsetWidth}px`);
    setTimeout(() => {
        track.classList.remove('is-settling');
        track.style.setProperty('--drag', '0px');
        settling = false;
        if (step) showDay(addDays(day, step));
    }, matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 300);
}

track.addEventListener('pointerdown', (event) => {
    if (event.button !== 0 || settling) return;
    swipe = { id: event.pointerId, x: event.clientX, y: event.clientY, time: event.timeStamp, active: false };
});
track.addEventListener('pointermove', (event) => {
    if (!swipe || event.pointerId !== swipe.id) return;
    const dx = event.clientX - swipe.x;
    const dy = event.clientY - swipe.y;
    if (!swipe.active) {
        if (Math.abs(dy) > 10 && Math.abs(dy) > Math.abs(dx)) swipe = null; // scrollt
        else if (Math.abs(dx) > 8) {
            swipe.active = true;
            track.setPointerCapture(event.pointerId);
        }
        if (!swipe?.active) return;
    }
    track.style.setProperty('--drag', `${dx}px`);
});
const endSwipe = (event) => {
    if (!swipe || event.pointerId !== swipe.id) return;
    const { active, x, time } = swipe;
    swipe = null;
    if (!active) return;
    track.addEventListener('click', swallowClick, { capture: true, once: true });
    setTimeout(() => track.removeEventListener('click', swallowClick, { capture: true }), 50);
    const dx = event.type === 'pointercancel' ? 0 : event.clientX - x;
    const quick = Math.abs(dx) / (event.timeStamp - time) > FLICK_SPEED && Math.abs(dx) > 30;
    slide(quick || Math.abs(dx) > track.offsetWidth / 3 ? -Math.sign(dx) : 0);
};
track.addEventListener('pointerup', endSwipe);
track.addEventListener('pointercancel', endSwipe);

byId('day-prev').addEventListener('click', () => slide(-1));
byId('day-next').addEventListener('click', () => slide(1));
document.addEventListener('keydown', (event) => {
    if (event.target.closest('input, select, dialog, [popover]') || event.altKey || event.metaKey || event.ctrlKey) return;
    if (event.key === 'ArrowLeft') slide(-1);
    if (event.key === 'ArrowRight') slide(1);
});

byId('day-current').addEventListener('click', async () => {
    const picked = await pickDay({
        value: day,
        today: today(),
        isBooked: (date) => state.reservations.some((entry) => onDays(entry, date, date)),
    });
    if (picked) showDay(picked);
});

/* ---------- Reservieren ----------
   Solange niemand den Start ändert, läuft er mit der Uhr mit; ebenso folgt das Ende dem Start. */

const MAX_REPEATS = 120; // wie im Server
const booking = {
    carId: null, start: null, end: null, startTouched: false, endTouched: false,
    repeatUnit: '', repeatEvery: 1, repeatUntil: null, // ohne eigene Wahl: fünf Termine
};
const sheet = initExpandableSheet(byId('booking'), byId('booking-more'), byId('booking-grabber'));

// Beim Blättern gilt der angezeigte Tag auch als Starttag, außer man hat schon selbst gewählt
function followShownDay() {
    if (booking.startTouched) return;
    booking.start = `${day > today() ? day : today()}T${timeOf(now())}`;
    if (!booking.endTouched || booking.end <= booking.start) booking.end = addMinutes(booking.start, 60);
}

function setStart(moment) {
    booking.startTouched = true;
    booking.start = moment;
    if (!booking.endTouched || booking.end <= moment) booking.end = addMinutes(moment, 60);
    renderBooking();
}

function setEnd(moment) {
    booking.endTouched = true;
    booking.end = moment;
    renderBooking();
}

function resetBooking() {
    booking.startTouched = false;
    booking.endTouched = false;
    byId('booking-note').value = '';
    Object.assign(booking, { repeatUnit: '', repeatEvery: 1, repeatUntil: null });
    followShownDay();
}

const repeatDays = () => booking.repeatEvery * (booking.repeatUnit === 'week' ? 7 : 1);

function repeatUntil() {
    const first = dayOf(booking.start);
    return booking.repeatUntil >= first ? booking.repeatUntil : addDays(first, 4 * repeatDays());
}

// Alle Termine der geplanten Reservierung; höchstens einer mehr als erlaubt
function occurrences() {
    const { start, end } = booking;
    if (!booking.repeatUnit) return [{ start, end }];
    const list = [];
    const until = repeatUntil();
    for (let shift = 0; dayOf(addMinutes(start, shift)) <= until && list.length <= MAX_REPEATS; shift += repeatDays() * 1440) {
        list.push({ start: addMinutes(start, shift), end: addMinutes(end, shift) });
    }
    return list;
}

function bookingProblem() {
    const { carId, start, end } = booking;
    if (!findCar(carId)) return { blocked: true };
    if (end <= start) return { blocked: true, message: t('error.range') };
    if (end <= now()) return { blocked: true, message: t('error.past') };

    const planned = occurrences();
    if (planned.length > MAX_REPEATS) return { blocked: true, message: t('error.repeat_many') };
    if (planned[1]?.start < end) return { blocked: true, message: t('error.repeat_overlap') };

    const others = bookingsOf(carId);
    const overlap = others.find((entry) => planned.some((slot) => entry.start < slot.end && entry.end > slot.start));
    if (overlap) {
        return { blocked: true, message: t(overlap.mine ? 'overlap_own' : 'overlap', { name: overlap.user, range: rangeLabel(overlap, today(), true) }) };
    }
    const sameDay = others.filter((entry) => !entry.mine && entry.end > now() && planned.some((slot) => onDays(entry, dayOf(slot.start), lastDay(slot.end))));
    if (sameDay.length) {
        const more = sameDay.length > 1 ? ` ${t('more_bookings', { count: sameDay.length - 1 })}` : '';
        return { blocked: false, message: t('same_day', { name: sameDay[0].user, range: rangeLabel(sameDay[0], today(), planned.length > 1) }) + more };
    }
    return { blocked: false };
}

function renderRepeat() {
    const { repeatUnit: unit, repeatEvery: every } = booking;
    const [everySelect, unitSelect, untilButton] = ['repeat-every', 'repeat-unit', 'repeat-until'].map(byId);
    everySelect.hidden = untilButton.hidden = !unit;
    everySelect.value = every;
    unitSelect.value = unit;
    untilButton.textContent = t('until', { time: formatDay(repeatUntil(), { day: '2-digit', month: '2-digit', year: '2-digit' }) });
    const count = occurrences().length;
    byId('booking-submit').textContent = count > 1 && count <= MAX_REPEATS ? t('reserve_times', { count }) : t('reserve');
}

// 'jede Woche', aber 'alle 2 Wochen'
function labelRepeatOptions() {
    const single = booking.repeatUnit && booking.repeatEvery === 1;
    for (const option of byId('repeat-every').options) {
        option.textContent = option.value === '1' ? t(`every_one_${booking.repeatUnit || 'day'}`) : t('every', { count: option.value });
    }
    for (const option of byId('repeat-unit').options) {
        if (option.value) option.textContent = t(`unit_${option.value}${single ? '' : 's'}`);
    }
}

byId('repeat-unit').addEventListener('change', ({ target }) => {
    booking.repeatUnit = target.value;
    labelRepeatOptions();
    renderBooking();
});
byId('repeat-every').addEventListener('change', ({ target }) => {
    booking.repeatEvery = Number(target.value);
    labelRepeatOptions();
    renderBooking();
});
byId('repeat-until').addEventListener('click', async () => {
    const picked = await pickDay({ value: repeatUntil(), today: today(), min: dayOf(booking.start), isBooked: carIsBooked });
    if (!picked) return;
    booking.repeatUntil = picked;
    renderBooking();
});
labelRepeatOptions();

let submitting = false;

function renderBooking() {
    followShownDay();
    if (!findCar(booking.carId)) booking.carId = allCars()[0]?.id ?? null;
    const car = findCar(booking.carId);

    byId('booking-car').replaceChildren(
        car ? carImage(car) : el('span.car-image', {}, icon('plus')),
        el('span.booking-car-name', {}, car?.name ?? t('add_car')));
    byId('start-date').textContent = dayLabel(dayOf(booking.start), today());
    byId('end-date').textContent = dayLabel(dayOf(booking.end), today());
    for (const [id, moment] of [['start-time', booking.start], ['end-time', booking.end]]) {
        const input = byId(id);
        // Während des Tippens nicht überschreiben
        if (document.activeElement !== input || !input.value) input.value = timeOf(moment);
    }

    renderRepeat();

    const { blocked, message } = bookingProblem();
    byId('booking-submit').disabled = blocked || submitting;
    const warning = byId('booking-warning');
    if (warning.textContent !== (message ?? '') || warning.dataset.blocked !== String(blocked)) {
        warning.dataset.blocked = String(blocked);
        warning.replaceChildren(...(message
            ? [el(`div.notice.${blocked ? 'notice-danger' : 'notice-warning'}`, {}, icon('warning'), el('span', {}, message))]
            : []));
    }

    byId('booking-list-title').textContent = car ? t('next_bookings', { car: car.name }) : '';
    const upcoming = car ? bookingsOf(car.id).filter((entry) => entry.end > now()) : [];
    byId('booking-list').replaceChildren(...(upcoming.length
        ? upcoming.map((entry) => el('div.booking-entry', {},
            avatar(entry.user, entry.avatar), el('strong', {}, nameOf(entry)), el('span', {}, rangeLabel(entry, today(), true))))
        : [el('p.muted', {}, car ? t('no_bookings') : '')]));
}

byId('start-date').addEventListener('click', async () => {
    const picked = await pickDay({ value: dayOf(booking.start), today: today(), min: today(), isBooked: carIsBooked });
    if (!picked) return;
    // Bei einem anderen Tag bleibt die Dauer erhalten
    const shift = minutesBetween(booking.start, booking.end);
    const moment = `${picked}T${timeOf(booking.start)}`;
    if (booking.endTouched && shift > 0) booking.end = addMinutes(moment, shift);
    setStart(moment);
});
byId('end-date').addEventListener('click', async () => {
    const picked = await pickDay({ value: dayOf(booking.end), today: today(), min: dayOf(booking.start), isBooked: carIsBooked });
    if (picked) setEnd(`${picked}T${timeOf(booking.end)}`);
});
byId('start-time').addEventListener('input', ({ target }) => {
    if (target.value) setStart(`${dayOf(booking.start)}T${target.value}`);
});
byId('end-time').addEventListener('input', ({ target }) => {
    if (target.value) setEnd(`${dayOf(booking.end)}T${target.value}`);
});
for (const id of ['start-time', 'end-time']) byId(id).addEventListener('blur', () => setTimeout(renderBooking));

const carIsBooked = (date) => bookingsOf(booking.carId).some((entry) => onDays(entry, date, date));

byId('booking').addEventListener('submit', async (event) => {
    event.preventDefault();
    if (submitting || bookingProblem().blocked) return;
    submitting = true;
    renderBooking();
    try {
        const { count } = await api('POST', '/api/reservations', {
            car_id: booking.carId, start: booking.start, end: booking.end, note: byId('booking-note').value,
            repeat: booking.repeatUnit ? { every: booking.repeatEvery, unit: booking.repeatUnit, until: repeatUntil() } : null,
        });
        resetBooking();
        labelRepeatOptions();
        sheet.setExpanded(false);
        showToast(count > 1 ? t('reserved_times', { count }) : t('reserved'));
    } catch (error) {
        showToast(error.message, true);
    }
    submitting = false;
    // Auch nach einem Fehler: Vielleicht war jemand anderes schneller
    await refresh().catch(renderBooking);
});

/* ---------- Auto auswählen und anlegen ---------- */

byId('booking-car').addEventListener('click', () => {
    if (!allCars().length) return addCar();
    const planned = occurrences();
    const isFree = (car) => !bookingsOf(car.id).some((entry) => planned.some((slot) => entry.start < slot.end && entry.end > slot.start));
    byId('car-picker-list').replaceChildren(...state.households.filter(({ cars }) => cars.length).flatMap((household) => [
        ...(state.households.length > 1 ? [el('h3', {}, household.name)] : []),
        ...household.cars.map((car) => el('button.picker-item', {
            type: 'button',
            'aria-pressed': String(car.id === booking.carId),
            onclick: () => {
                booking.carId = car.id;
                byId('car-picker').close();
                renderBooking();
            },
        }, carImage(car), el('strong', {}, car.name),
        el(`span.tag.${isFree(car) ? 'tag-free' : 'tag-taken'}`, {}, t(isFree(car) ? 'free' : 'taken')))),
    ]));
    byId('car-picker').showModal();
});

function addCar(householdId) {
    if (!state.has_households) return byId('household-dialog').showModal();
    if (!state.households.length) return window.location.assign('/profile');
    openCarDialog({ households: state.households });
    if (householdId) carForm.elements.household_id.value = householdId;
}

/* ---------- Laufende Reservierung ---------- */

const runningDialog = byId('running-dialog');
const dismissedKey = (id) => `running-dismissed-${id}`;
let shownRunningId = null;

const runningReservations = () => {
    const moment = now();
    return state.reservations.filter((entry) => entry.mine && entry.start <= moment && entry.end > moment);
};

function durationLabel(minutes) {
    const parts = [
        [Math.floor(minutes / 1440), 'days'],
        [Math.floor(minutes / 60) % 24, 'hours'],
        [minutes % 60, 'minutes'],
    ].filter(([count]) => count > 0);
    return parts.slice(0, 2).map(([count, unit]) => t(unit, { count })).join(' ');
}

function renderRunning() {
    const running = runningReservations();
    byId('running-bars').replaceChildren(...running.map((entry) => {
        const car = findCar(entry.car_id);
        const until = lastDay(entry.end) === today() ? timeOf(entry.end) : `${dayLabel(dayOf(entry.end), today())} ${timeOf(entry.end)}`;
        return el('button.running-bar.glass', { type: 'button', '--car-color': car.color, onclick: () => openRunning(entry) },
            icon('car', true), el('span', {}, t('running_bar', { car: car.name, time: until })));
    }));

    if (runningDialog.open) {
        const shown = running.find(({ id }) => id === shownRunningId);
        if (shown) fillRunning(shown);
        else runningDialog.close();
    } else if (!document.querySelector('dialog[open], [popover]:not(#toast):popover-open')) {
        const next = running.find(({ id }) => !sessionStorage.getItem(dismissedKey(id)));
        if (next) openRunning(next);
    }
}

function openRunning(entry) {
    shownRunningId = entry.id;
    fillRunning(entry);
    runningDialog.showModal();
}

// Wer das Auto am Tag der Rückgabe noch braucht
function nextUserNotice(entry) {
    const lastBookedDay = lastDay(entry.end);
    const following = bookingsOf(entry.car_id).filter((other) =>
        !other.mine && other.start >= entry.end && dayOf(other.start) === lastBookedDay);
    if (!following.length) return null;
    const [next] = following;
    const time = lastBookedDay === today() ? timeOf(next.start) : `${dayLabel(lastBookedDay, today())} ${timeOf(next.start)}`;
    const more = following.length > 1 ? ` ${t('more_bookings', { count: following.length - 1 })}` : '';
    return el('div.notice.notice-warning', {}, icon('warning'), el('span', {}, t('next_user', { name: next.user, time }) + more));
}

function fillRunning(entry) {
    const car = findCar(entry.car_id);
    byId('running-image').replaceChildren(carImage(car, 'is-hero'));
    byId('running-car').textContent = car.name;
    byId('running-left').textContent = t('time_left', { time: durationLabel(minutesBetween(now(), entry.end)) });
    byId('running-range').textContent = rangeLabel(entry, today());
    const progress = minutesBetween(entry.start, now()) / minutesBetween(entry.start, entry.end);
    byId('running-progress').style.setProperty('--progress', `${Math.round(progress * 100)}%`);
    const notice = nextUserNotice(entry);
    byId('running-next').hidden = !notice;
    byId('running-next').replaceChildren(...(notice ? [notice] : []));
    const fuel = runningDialog.querySelector('[data-fuel]');
    fuel.dataset.carId = car.id;
    fuel.setAttribute('aria-pressed', String(car.fuel_low));
}

initSwipeToClose(runningDialog);
runningDialog.addEventListener('close', () => {
    // Nach dem Wegwischen nicht erneut aufdrängen; über die Leiste oben kommt man zurück
    if (shownRunningId) sessionStorage.setItem(dismissedKey(shownRunningId), '1');
    shownRunningId = null;
});
runningDialog.addEventListener('fuelchange', ({ target, detail }) => {
    findCar(Number(target.dataset.carId)).fuel_low = detail;
    renderDays();
});
byId('running-release').addEventListener('click', ({ currentTarget }) => runAction(currentTarget, async () => {
    await api('POST', `/api/reservations/${shownRunningId}/release`);
    runningDialog.close();
    showToast(t('released'));
    await refresh();
}));

/* ---------- Start ---------- */

// Platz für die schwebenden Teile, damit beim Scrollen jede Zeile frei liegen kann
const reserveSpace = new ResizeObserver(() => {
    const root = byId('days').style;
    root.setProperty('--topbar', `${byId('topbar').offsetHeight}px`);
    // Das hochgezogene Fenster verdeckt die Liste absichtlich
    root.setProperty('--booking', `${byId('booking').offsetHeight - byId('booking-more').offsetHeight}px`);
});
reserveSpace.observe(byId('topbar'));
reserveSpace.observe(byId('booking'));

const requestedCar = findCar(Number(params.get('car')));
if (requestedCar) booking.carId = requestedCar.id;
render();
if (day <= state.since) refreshQuietly();
