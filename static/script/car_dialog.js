// Fenster zum Anlegen (ohne car) und Bearbeiten eines Autos.

let editedCar = null;

const carDialog = document.getElementById('car-dialog');
const carForm = document.getElementById('car-form');
const customColor = document.getElementById('car-custom-color');

function openCarDialog({ car = null, households }) {
    editedCar = car;
    carForm.reset();
    carForm.elements.remove_image.value = 'false';
    document.getElementById('car-dialog-title').textContent = t(car ? 'car_edit' : 'car_new');
    document.getElementById('car-delete').hidden = !car;
    carForm.elements.household_id.replaceChildren(...households.map(({ id, name }) => new Option(name, id)));
    document.getElementById('car-household').hidden = Boolean(car) || households.length < 2;
    if (car) {
        carForm.elements.name.value = car.name;
        const swatch = carForm.querySelector(`.swatch[value="${car.color}"]`);
        if (swatch) swatch.checked = true;
        else setCustomColor(car.color);
    }
    showPickedImage(carForm.querySelector('[data-image-picker]'), car?.image, car?.cutout);
    updateCarPreview();
    carDialog.showModal();
}

function setCustomColor(color) {
    customColor.value = color;
    carForm.querySelectorAll('input.swatch').forEach((swatch) => { swatch.checked = false; });
}

function pickedColor() {
    return carForm.querySelector('input.swatch:checked')?.value ?? customColor.value;
}

function updateCarPreview() {
    const isCustom = !carForm.querySelector('input.swatch:checked');
    const label = customColor.parentElement;
    label.classList.toggle('is-checked', isCustom);
    if (isCustom) label.style.setProperty('--car-color', customColor.value);
    else label.style.removeProperty('--car-color');
    document.getElementById('car-preview').style.setProperty('--car-color', pickedColor());
}

carForm.addEventListener('change', updateCarPreview);
customColor.addEventListener('input', () => {
    setCustomColor(customColor.value);
    updateCarPreview();
});

carForm.addEventListener('submit', (event) => {
    event.preventDefault();
    runAction(carForm.querySelector('[type="submit"]'), async () => {
        const data = new FormData(carForm);
        data.set('color', pickedColor());
        await api(editedCar ? 'PATCH' : 'POST', editedCar ? `/api/cars/${editedCar.id}` : '/api/cars', data);
        toastAfterReload(t('saved'));
        window.location.reload();
    });
});

document.getElementById('car-delete').addEventListener('click', async (event) => {
    const button = event.currentTarget;
    if (!await askConfirmation(t('confirm_car', { name: editedCar.name }))) return;
    runAction(button, async () => {
        await api('DELETE', `/api/cars/${editedCar.id}`);
        window.location.reload();
    });
});
