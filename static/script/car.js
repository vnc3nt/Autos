// Detailseite eines Autos. Der Tank-Umschalter steckt in common.js.

document.querySelectorAll('[data-cancel-reservation]').forEach((button) => {
    button.addEventListener('click', async () => {
        if (!await askConfirmation(t('confirm_cancel'), t('confirm_cancel_button'))) return;
        runAction(button, async () => {
            await api('DELETE', `/api/reservations/${button.dataset.cancelReservation}`);
            window.location.reload();
        });
    });
});
