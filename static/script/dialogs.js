// Gemeinsames Verhalten aller <dialog>-Fenster sowie Rückfragen
// im Design der App (statt confirm() des Browsers).

function syncPageScrollLock() {
    const hasOpenOverlay = document.querySelector("dialog[open]");
    document.body.classList.toggle("dialog-open", Boolean(hasOpenOverlay));
}

document.addEventListener("DOMContentLoaded", () => {
    const initDialog = (dialog) => {
        dialog.addEventListener("close", syncPageScrollLock);
        // Klick auf den abgedunkelten Hintergrund schließt; Klicks im Dialog treffen nie diesen Bereich
        dialog.addEventListener("pointerdown", (event) => {
            const box = dialog.getBoundingClientRect();
            const outside = event.clientX < box.left || event.clientX > box.right
                || event.clientY < box.top || event.clientY > box.bottom;
            if (event.target === dialog && outside) dialog.close();
        });
    };
    document.querySelectorAll("dialog").forEach(initDialog);
});

// Fenster sitzen am Handy unten und rücken über die Bildschirmtastatur
window.visualViewport?.addEventListener("resize", liftAboveKeyboard);
window.visualViewport?.addEventListener("scroll", liftAboveKeyboard);

function liftAboveKeyboard() {
    const { height, offsetTop } = window.visualViewport;
    const covered = Math.max(0, Math.round(window.innerHeight - height - offsetTop));
    document.documentElement.style.setProperty("--keyboard", `${covered}px`);
}

const nativeShowModal = HTMLDialogElement.prototype.showModal;
HTMLDialogElement.prototype.showModal = function () {
    this.tabIndex = -1;
    nativeShowModal.call(this);
    // Der Browser fokussiert sonst den ersten Button und hebt ihn dadurch hervor
    if (document.activeElement?.matches("button")) this.focus();
    syncPageScrollLock();
};

function openMessageDialog(message, buttons) {
    return new Promise((resolve) => {
        const dialog = document.createElement("dialog");
        dialog.className = "dialog glass";
        dialog.setAttribute("role", "alertdialog");

        const header = document.createElement("div");
        header.className = "dialog-header";
        const text = document.createElement("h2");
        text.id = "message-dialog-text";
        text.textContent = message;
        header.append(text);
        dialog.setAttribute("aria-labelledby", text.id);

        const actions = document.createElement("div");
        actions.className = "dialog-actions";
        buttons.forEach(({ label, value, style }) => {
            const button = document.createElement("button");
            button.type = "button";
            button.className = `btn ${style || ""}`.trim();
            button.textContent = label;
            button.addEventListener("click", () => dialog.close(value));
            actions.append(button);
        });

        dialog.append(header, actions);
        dialog.addEventListener("close", () => {
            dialog.remove();
            syncPageScrollLock();
            resolve(dialog.returnValue);
        });
        document.body.append(dialog);
        dialog.showModal();
    });
}

async function askConfirmation(message, label = document.body.dataset.delete) {
    return await openMessageDialog(message, [
        { label: document.body.dataset.cancel, value: "no" },
        { label, value: "yes", style: "btn-danger" }
    ]) === "yes";
}
