// Detailseite eines Autos. Das Tanksymbol steckt in common.js.

document.querySelectorAll('[data-cancel-reservation]').forEach((button) => {
    button.addEventListener('click', async () => {
        let following = '';
        if ('repeats' in button.dataset) {
            const choice = await openMessageDialog(t('confirm_cancel_series'), [
                { label: t('cancel_one'), value: 'one', style: 'btn-danger' },
                { label: t('cancel_following'), value: 'following', style: 'btn-danger' },
                { label: document.body.dataset.cancel, value: 'no' },
            ]);
            if (choice !== 'one' && choice !== 'following') return;
            if (choice === 'following') following = '?following=1';
        } else if (!await askConfirmation(t('confirm_cancel'), t('confirm_cancel_button'))) return;
        runAction(button, async () => {
            await api('DELETE', `/api/reservations/${button.dataset.cancelReservation}${following}`);
            window.location.reload();
        });
    });
});
