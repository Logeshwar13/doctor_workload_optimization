// Additional helper functions for index.html

// Store current appointment being rescheduled
let currentRescheduleAppointment = null;

// Handle Single Appointment Reschedule - Show Modal
async function handleSingleReschedule(appointmentId, doctorName, patientId, currentTime) {
    if (!appointmentId) {
        alert('No appointment ID provided');
        return;
    }

    // Store appointment details
    currentRescheduleAppointment = {
        id: appointmentId,
        doctor: doctorName || 'Unknown',
        patient: patientId || 'Unknown',
        currentTime: currentTime || 'Unknown'
    };

    // Populate modal
    document.getElementById('rescheduleDoctor').textContent = currentRescheduleAppointment.doctor;
    document.getElementById('reschedulePatient').textContent = currentRescheduleAppointment.patient;
    document.getElementById('rescheduleCurrentTime').textContent = currentRescheduleAppointment.currentTime;

    // Set default date to today
    const today = new Date().toISOString().split('T')[0];
    document.getElementById('rescheduleDate').value = today;
    document.getElementById('rescheduleDate').min = today;

    // Initialize clock picker for reschedule modal
    initRescheduleClockPicker();

    // Show modal
    document.getElementById('rescheduleModal').classList.add('active');
}

// Initialize Clock Picker for Reschedule Modal
function initRescheduleClockPicker() {
    const picker = document.getElementById('rescheduleClockPicker');
    const hand = document.getElementById('rescheduleClockHand');
    const display = document.getElementById('rescheduleTimeDisplay');
    const input = document.getElementById('rescheduleTime');

    // Clear existing numbers
    const existingNumbers = picker.querySelectorAll('.clock-number');
    existingNumbers.forEach(num => num.remove());

    for (let i = 8; i <= 18; i++) {
        const num = document.createElement('div');
        num.className = 'clock-number';
        num.innerText = i;
        const angle = (i - 12) * 30;
        const radius = 80;
        const x = Math.sin(angle * Math.PI / 180) * radius;
        const y = -Math.cos(angle * Math.PI / 180) * radius;
        num.style.transform = `translate(${x}px, ${y}px)`;

        num.onclick = () => {
            picker.querySelectorAll('.clock-number').forEach(n => n.classList.remove('active'));
            num.classList.add('active');
            const time = `${i.toString().padStart(2, '0')}:00`;
            display.innerText = time;
            input.value = time;
            hand.style.transform = `rotate(${angle}deg)`;
        };

        if (i === 8) num.classList.add('active');
        picker.appendChild(num);
    }
}

// Confirm Reschedule
async function confirmReschedule() {
    if (!currentRescheduleAppointment) {
        alert('No appointment selected');
        return;
    }

    const API = "http://127.0.0.1:5000/api";
    const newDate = document.getElementById('rescheduleDate').value;
    const newTime = document.getElementById('rescheduleTime').value + ':00';

    if (!newDate || !newTime) {
        document.getElementById('rescheduleResult').innerHTML =
            '<div class="alert alert-error">Please select both date and time</div>';
        return;
    }

    try {
        const response = await fetch(`${API}/appointments/update`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                appointment_id: currentRescheduleAppointment.id,
                date: newDate,
                time: newTime
            })
        });

        const result = await response.json();

        if (result.success) {
            alert(`✅ Successfully rescheduled!\n\nNew appointment: ${newDate} at ${newTime}`);
            closeRescheduleModal();
            if (typeof closeOptimizationModal === 'function') closeOptimizationModal();
            if (typeof loadAllData === 'function') await loadAllData();
        } else {
            document.getElementById('rescheduleResult').innerHTML =
                `<div class="alert alert-error">${result.message}</div>`;
        }
    } catch (error) {
        document.getElementById('rescheduleResult').innerHTML =
            `<div class="alert alert-error">Error: ${error.message}</div>`;
    }
}

// Delete Appointment
async function deleteAppointment() {
    if (!currentRescheduleAppointment) {
        alert('No appointment selected');
        return;
    }

    // Confirm deletion
    const confirmDelete = confirm(`⚠️ Are you sure you want to DELETE this appointment?\n\nDoctor: ${currentRescheduleAppointment.doctor}\nPatient ID: ${currentRescheduleAppointment.patient}\nTime: ${currentRescheduleAppointment.currentTime}\n\n👉 This action cannot be undone!`);

    if (!confirmDelete) {
        return;
    }

    const API = "http://127.0.0.1:5000/api";

    try {
        const response = await fetch(`${API}/appointments/cancel`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                appointment_id: currentRescheduleAppointment.id
            })
        });

        const result = await response.json();

        if (result.success) {
            alert(`✅ Appointment deleted successfully!`);
            closeRescheduleModal();
            if (typeof closeOptimizationModal === 'function') closeOptimizationModal();
            if (typeof loadAllData === 'function') await loadAllData();
        } else {
            document.getElementById('rescheduleResult').innerHTML =
                `<div class="alert alert-error">${result.message}</div>`;
        }
    } catch (error) {
        document.getElementById('rescheduleResult').innerHTML =
            `<div class="alert alert-error">Error: ${error.message}</div>`;
    }
}

// Close Reschedule Modal
function closeRescheduleModal() {
    document.getElementById('rescheduleModal').classList.remove('active');
    document.getElementById('rescheduleResult').innerHTML = '';
    currentRescheduleAppointment = null;
}

// Doctor Modal Functions
function openDoctorModal() {
    document.getElementById('doctorModal').classList.add('active');
}

function closeDoctorModal() {
    document.getElementById('doctorModal').classList.remove('active');
    // Clear form
    document.getElementById('doctorName').value = '';
    document.getElementById('doctorExperience').value = '';
    document.getElementById('doctorMaxPatients').value = '20';
    document.getElementById('doctorResult').innerHTML = '';
}

async function addNewDoctor() {
    const API = "http://127.0.0.1:5000/api";
    const name = document.getElementById('doctorName').value;
    const spec = document.getElementById('doctorSpecialization').value;
    const exp = parseInt(document.getElementById('doctorExperience').value);
    const maxPatients = parseInt(document.getElementById('doctorMaxPatients').value);
    const shift = document.getElementById('doctorShift').value;

    if (!name || !exp) {
        document.getElementById('doctorResult').innerHTML =
            '<div class="alert alert-error">Please fill in all required fields</div>';
        return;
    }

    try {
        const response = await fetch(`${API}/doctors/add`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                name: name,
                specialization: spec,
                experience: exp,
                max_patients: maxPatients,
                shift_preference: shift
            })
        });

        const result = await response.json();

        document.getElementById('doctorResult').innerHTML =
            `<div class=\"alert ${result.success ? 'alert-success' : 'alert-error'}\">${result.message}</div>`;

        if (result.success) {
            setTimeout(() => {
                closeDoctorModal();
                if (typeof loadAllData === 'function') loadAllData();
            }, 2000);
        }
    } catch (error) {
        document.getElementById('doctorResult').innerHTML =
            `<div class="alert alert-error">Error: ${error.message}</div>`;
    }
}
