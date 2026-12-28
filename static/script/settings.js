// Einstellungen: Design und sichtbare Haushalte werden sofort gespeichert.

document.querySelectorAll('[data-theme-value]').forEach((button) => {
    button.addEventListener('click', () => runAction(button, async () => {
        const theme = button.dataset.themeValue;
        await api('POST', '/set-theme', { theme });
        localStorage.setItem('app-theme', theme);
        applyTheme(theme);
        document.querySelectorAll('[data-theme-value]').forEach((other) => {
            other.setAttribute('aria-pressed', String(other === button));
        });
    }));
});

document.querySelectorAll('[data-household-visible]').forEach((toggle) => {
    toggle.addEventListener('change', async () => {
        try {
            await api('PATCH', `/api/households/${toggle.dataset.householdVisible}`, { visible: toggle.checked });
        } catch (error) {
            toggle.checked = !toggle.checked;
            showToast(error.message, true);
        }
    });
});
