// Conflict Resolution Modal Functions

let currentConflicts = [];

// Show the conflict modal
function showConflictModal(result) {
    // Create modal if it doesn't exist
    let modal = document.getElementById('conflictModal');
    
    if (!modal) {
        // Create modal HTML
        const modalHTML = `
            <div class="conflict-modal" id="conflictModal">
                <div class="conflict-modal-content">
                    <h2 style="color: #ff9800; margin-bottom: 20px; font-size: 24px;">
                        ⚠️ Cannot Fully Optimize
                    </h2>
                    <p id="conflictMessage" style="color: #666; line-height: 1.6; margin-bottom: 20px;"></p>
                    <div id="conflictDetails" style="background: #f8f9fa; padding: 15px; border-radius: 10px; margin-bottom: 25px; border-left: 4px solid #ff9800;"></div>
                    <div style="display: flex; gap: 12px; margin-top: 25px;">
                        <button class="btn" style="flex: 1; padding: 14px 20px; font-size: 15px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white;" onclick="rescheduleConflicts()">
                            🔄 Reschedule Appointments
                        </button>
                        <button class="btn" style="flex: 1; padding: 14px 20px; font-size: 15px; background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%); color: white;" onclick="suggestHiring()">
                            👥 Need More Doctors
                        </button>
                        <button class="btn" style="padding: 14px 20px; font-size: 15px; background: #e0e0e0; color: #666;" onclick="closeConflictModal()">
                            Dismiss
                        </button>
                    </div>
                </div>
            </div>
        `;
        
        // Add CSS
        const style = document.createElement('style');
        style.textContent = `
            .conflict-modal {
                display: none;
                position: fixed;
                top: 0;
                left: 0;
                width: 100%;
                height: 100%;
                background: rgba(0, 0, 0, 0.6);
                z-index: 2000;
                justify-content: center;
                align-items: center;
            }
            
            .conflict-modal.active {
                display: flex !important;
            }
            
            .conflict-modal-content {
                background: white;
                padding: 40px;
                border-radius: 20px;
                max-width: 550px;
                width: 90%;
                box-shadow: 0 10px 40px rgba(0, 0, 0, 0.3);
                animation: modalSlideIn 0.3s ease-out;
            }
            
            @keyframes modalSlideIn {
                from {
                    transform: translateY(-50px);
                    opacity: 0;
                }
                to {
                    transform: translateY(0);
                    opacity: 1;
                }
            }
        `;
        
        document.head.appendChild(style);
        document.body.insertAdjacentHTML('beforeend', modalHTML);
        modal = document.getElementById('conflictModal');
    }
    
    // Set content
    document.getElementById('conflictMessage').innerText = result.message;
    
    let detailsHTML = `<strong>${result.unmovable_count} appointments</strong> couldn't be redistributed because all doctors in the same specialization are busy at those time slots.<br><br>`;
    detailsHTML += `<strong>✅ Successfully redistributed:</strong> ${result.redistributed} appointments<br>`;
    detailsHTML += `<strong>⚠️ Need attention:</strong> ${result.unmovable_count} appointments`;
    
    document.getElementById('conflictDetails').innerHTML = detailsHTML;
    
    // Store conflicts
    currentConflicts = result.unmovable_appointments || [];
    
    // Show modal
    modal.classList.add('active');
}

function closeConflictModal() {
    const modal = document.getElementById('conflictModal');
    if (modal) modal.classList.remove('active');
}

async function rescheduleConflicts() {
    if (currentConflicts.length === 0) {
        alert("No conflicts to reschedule");
        return;
    }

    const appointmentIds = currentConflicts
        .filter(c => c.appointment_id)
        .map(c => c.appointment_id);

    if (appointmentIds.length === 0) {
        alert("No valid appointment IDs found");
        return;
    }

    try {
        const r = await fetch(`${API}/optimize/reschedule-conflicts`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ appointment_ids: appointmentIds })
        });

        const result = await r.json();
        
        let message = result.message;
        if (result.rescheduled > 0) {
            message += `\n\nRescheduled appointments:\n`;
            result.rescheduled_appointments.forEach(r => {
                message += `\n• ${r.doctor}: ${r.old_time} → ${r.new_time}`;
            });
        }

        alert(message);
        closeConflictModal();
        if (typeof loadAllData === 'function') await loadAllData();

        // Run optimization again if successful
        if (result.rescheduled > 0) {
            setTimeout(() => {
                if (confirm("✅ Rescheduling complete!\n\nRun optimization again?")) {
                    if (typeof optimizeWorkload === 'function') optimizeWorkload();
                }
            }, 500);
        }

    } catch (e) {
        alert("Error rescheduling: " + e.message);
    }
}

function suggestHiring() {
    const specializations = [...new Set(currentConflicts.map(c => c.specialization || 'Unknown'))];
    
    let message = "💡 HIRING RECOMMENDATION\n\n";
    message += `Based on workload analysis, consider hiring additional doctors in:\n\n`;
    
    specializations.forEach(spec => {
        const count = currentConflicts.filter(c => c.specialization === spec).length;
        message += `• ${spec}: +1 doctor (${count} unresolved conflicts)\n`;
    });
    
    message += "\nThis will help distribute the workload more evenly and reduce waiting times.";
    
    alert(message);
    closeConflictModal();
}
