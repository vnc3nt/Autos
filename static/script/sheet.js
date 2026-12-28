// Fenster zum Ziehen: das Reservierungsfenster wächst nach oben, Vollbilder schließen nach unten.

const DRAG_START = 6;      // Pixel, ab denen ein Tippen als Ziehen gilt
const FLICK_SPEED = 0.45;  // Pixel pro Millisekunde

// Ruft onMove(Strecke) und onEnd(Strecke, Geschwindigkeit) auf; ein Klick nach dem Ziehen entfällt.
function trackVerticalDrag(element, { canStart = () => true, onStart, onMove, onEnd }) {
    let drag = null;

    element.addEventListener('pointerdown', (event) => {
        if (event.button !== 0 || !canStart(event)) return;
        drag = { id: event.pointerId, startY: event.clientY, active: false, lastY: event.clientY, lastTime: event.timeStamp, speed: 0 };
    });
    // Am Fenster statt am Element: Eine schnelle Maus ist sonst schon außerhalb, bevor das Ziehen beginnt
    window.addEventListener('pointermove', (event) => {
        if (!drag || event.pointerId !== drag.id) return;
        const distance = event.clientY - drag.startY;
        if (!drag.active) {
            if (Math.abs(distance) < DRAG_START) return;
            drag.active = true;
            element.setPointerCapture(drag.id);
            onStart?.();
        }
        const elapsed = event.timeStamp - drag.lastTime;
        if (elapsed > 0) drag.speed = (event.clientY - drag.lastY) / elapsed;
        drag.lastY = event.clientY;
        drag.lastTime = event.timeStamp;
        onMove(distance);
    });
    const finish = (event) => {
        if (!drag || event.pointerId !== drag.id) return;
        const { active, startY, speed, lastTime } = drag;
        drag = null;
        if (!active) return;
        element.addEventListener('click', swallowClick, { capture: true, once: true });
        setTimeout(() => element.removeEventListener('click', swallowClick, { capture: true }), 50);
        onEnd(event.type === 'pointercancel' ? 0 : event.clientY - startY, event.timeStamp - lastTime > 80 ? 0 : speed);
    };
    window.addEventListener('pointerup', finish);
    window.addEventListener('pointercancel', finish);
}

function swallowClick(event) {
    event.preventDefault();
    event.stopPropagation();
}

function initExpandableSheet(sheet, more, grabber) {
    const content = more.firstElementChild;
    let startHeight = 0;
    let expanded = false;

    const setExpanded = (value) => {
        expanded = value;
        more.classList.add('is-settling');
        more.style.setProperty('--more', value ? `${content.scrollHeight}px` : '0px');
        more.inert = !value;
        sheet.classList.toggle('is-expanded', value);
        grabber.setAttribute('aria-expanded', String(value));
        if (!value) more.scrollTop = 0;
    };

    trackVerticalDrag(sheet, {
        canStart: (event) => !more.contains(event.target),
        onStart: () => {
            more.classList.remove('is-settling');
            startHeight = more.offsetHeight;
        },
        onMove: (distance) => {
            const height = Math.min(Math.max(startHeight - distance, 0), content.scrollHeight);
            more.style.setProperty('--more', `${height}px`);
        },
        onEnd: (distance, speed) => {
            if (Math.abs(speed) > FLICK_SPEED) setExpanded(speed < 0);
            else setExpanded(more.offsetHeight > Math.min(content.scrollHeight, 240) / 2);
        },
    });
    grabber.addEventListener('click', () => setExpanded(!expanded));
    // Mehr oder weniger Einträge ändern die Höhe
    new ResizeObserver(() => expanded && more.style.setProperty('--more', `${content.scrollHeight}px`)).observe(content);
    return { setExpanded };
}

function initSwipeToClose(dialog) {
    const settle = (offset) => {
        dialog.classList.add('is-settling');
        dialog.style.transform = offset;
    };
    trackVerticalDrag(dialog, {
        onStart: () => dialog.classList.remove('is-settling'),
        onMove: (distance) => { dialog.style.transform = `translateY(${Math.max(distance, distance / 8)}px)`; },
        onEnd: (distance, speed) => {
            if (distance > dialog.offsetHeight / 4 || (distance > 0 && speed > FLICK_SPEED)) {
                settle('translateY(110%)');
                setTimeout(() => dialog.close(), motionTime('motion'));
            } else {
                settle('');
            }
        },
    });
    dialog.addEventListener('close', () => {
        dialog.classList.remove('is-settling');
        dialog.style.transform = '';
    });
}
