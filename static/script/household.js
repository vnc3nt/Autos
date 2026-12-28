// Haushalt bearbeiten: Name, Autos, Mitglieder und Einladung.

const household = JSON.parse(document.getElementById('household-data').textContent);
const householdUrl = `/api/households/${household.id}`;

document.getElementById('rename-form').addEventListener('submit', (event) => {
    event.preventDefault();
    const form = event.target;
    runAction(form.querySelector('button'), async () => {
        await api('PATCH', householdUrl, { name: form.elements.name.value });
        toastAfterReload(t('saved'));
        window.location.reload();
    });
});

document.getElementById('add-car').addEventListener('click', () => openCarDialog({ households: [household] }));
document.querySelectorAll('[data-edit-car]').forEach((button) => {
    const car = household.cars.find(({ id }) => id === Number(button.dataset.editCar));
    button.addEventListener('click', () => openCarDialog({ car, households: [household] }));
});

document.querySelectorAll('[data-remove-member]').forEach((button) => {
    button.addEventListener('click', async () => {
        const question = t('confirm_member', { name: button.dataset.name });
        if (!await askConfirmation(question, t('confirm_member_button'))) return;
        runAction(button, async () => {
            await api('DELETE', `${householdUrl}/members/${button.dataset.removeMember}`);
            window.location.reload();
        });
    });
});

const inviteUrl = document.getElementById('invite-url');
const shareButton = document.getElementById('invite-share');
shareButton.hidden = !navigator.share;

document.getElementById('invite').addEventListener('click', (event) => {
    runAction(event.currentTarget, async () => {
        inviteUrl.value = (await api('POST', `${householdUrl}/invite`)).url;
        document.getElementById('invite-dialog').showModal();
    });
});
document.getElementById('invite-copy').addEventListener('click', async () => {
    try {
        await navigator.clipboard.writeText(inviteUrl.value);
        showToast(t('copied'));
    } catch {
        inviteUrl.select(); // dann eben von Hand kopieren
    }
});
shareButton.addEventListener('click', () => {
    navigator.share({ title: household.name, url: inviteUrl.value }).catch(() => {}); // abgebrochen
});

document.getElementById('leave').addEventListener('click', async (event) => {
    const button = event.currentTarget;
    if (!await askConfirmation(t(household.alone ? 'confirm_leave_last' : 'confirm_leave', household), t('confirm_leave_button'))) return;
    runAction(button, async () => {
        await api('DELETE', `${householdUrl}/members/${household.me}`);
        window.location.assign('/profile');
    });
});
document.getElementById('delete-household')?.addEventListener('click', async (event) => {
    const button = event.currentTarget;
    if (!await askConfirmation(t('confirm_household', household))) return;
    runAction(button, async () => {
        await api('DELETE', householdUrl);
        window.location.assign('/profile');
    });
});
