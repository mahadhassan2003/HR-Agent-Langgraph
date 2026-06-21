let allCandidates = [];
let rejectedCandidates = [];
let invitedCandidates = [];
let currentStep = 1;

// Frontend Logging System
let logs = [];
let logFilters = {
    info: true,
    success: true,
    warning: true,
    error: true
};

function addLog(level, message, details = null) {
    const timestamp = new Date().toLocaleTimeString();
    const logEntry = {
        timestamp,
        level,
        message,
        details,
        id: Date.now() + Math.random()
    };

    logs.unshift(logEntry); // Add to beginning

    // Keep only last 100 logs
    if (logs.length > 100) {
        logs = logs.slice(0, 100);
    }

    updateLogDisplay();
    updateLogCount();

    // Auto-show console for errors
    if (level === 'error') {
        showLogConsole();
    }
}

function updateLogDisplay() {
    const logContent = document.getElementById('log-content');
    if (!logContent) return;

    const filteredLogs = logs.filter(log => logFilters[log.level]);

    logContent.innerHTML = filteredLogs.map(log => `
        <div class="log-entry" data-level="${log.level}">
            <span class="log-timestamp">${log.timestamp}</span>
            <span class="log-level ${log.level}">${log.level}</span>
            <span class="log-message">${log.message}${log.details ? ` - ${log.details}` : ''}</span>
        </div>
    `).join('');

    // Auto-scroll to bottom
    logContent.scrollTop = logContent.scrollHeight;
}

function updateLogCount() {
    const logCount = document.getElementById('log-count');
    if (logCount) {
        const errorCount = logs.filter(log => log.level === 'error').length;
        logCount.textContent = errorCount;
        logCount.style.display = errorCount > 0 ? 'flex' : 'none';
    }
}

function toggleLogConsole() {
    const logConsole = document.getElementById('log-console');
    if (logConsole) {
        const isVisible = logConsole.style.display !== 'none';
        logConsole.style.display = isVisible ? 'none' : 'flex';
        if (!isVisible) {
            updateLogDisplay();
        }
    }
}

function showLogConsole() {
    const logConsole = document.getElementById('log-console');
    if (logConsole) {
        logConsole.style.display = 'flex';
        updateLogDisplay();
    }
}

function toggleLogLevel(level) {
    logFilters[level] = !logFilters[level];
    const btn = document.querySelector(`[data-level="${level}"]`);
    if (btn) {
        btn.classList.toggle('active', logFilters[level]);
    }
    updateLogDisplay();
}

function clearLogs() {
    logs = [];
    updateLogDisplay();
    updateLogCount();
}

// Initialize log level buttons
function initializeLogButtons() {
    Object.keys(logFilters).forEach(level => {
        const btn = document.querySelector(`[data-level="${level}"]`);
        if (btn) {
            btn.classList.toggle('active', logFilters[level]);
        }
    });
}

// Theme functionality
function toggleTheme() {
    const currentTheme = document.documentElement.getAttribute('data-theme');
    const newTheme = currentTheme === 'light' ? 'dark' : 'light';

    document.documentElement.setAttribute('data-theme', newTheme);
    localStorage.setItem('theme', newTheme);

    const themeText = document.getElementById('theme-text');
    if (themeText) {
        themeText.textContent = newTheme === 'light' ? 'Dark' : 'Light';
    }
}

// Snackbar notifications
function showSnackbar(message, type = 'info') {
    const snackbar = document.createElement('div');
    snackbar.className = `snackbar snackbar-${type}`;
    snackbar.textContent = message;
    snackbar.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        padding: 12px 24px;
        border-radius: 8px;
        color: white;
        font-weight: 500;
        z-index: 1000;
        transform: translateX(400px);
        transition: transform 0.3s ease;
    `;

    // Set colors based on type
    const colors = {
        success: '#10b981',
        error: '#ef4444',
        warning: '#f59e0b',
        info: '#3b82f6'
    };
    snackbar.style.backgroundColor = colors[type] || colors.info;

    document.body.appendChild(snackbar);

    setTimeout(() => {
        snackbar.style.transform = 'translateX(0)';
    }, 100);

    setTimeout(() => {
        snackbar.style.transform = 'translateX(400px)';
        setTimeout(() => {
            if (document.body.contains(snackbar)) {
                document.body.removeChild(snackbar);
            }
        }, 300);
    }, 4000);
}

// Stepper navigation
function goToStep(step) {
    currentStep = step;

    // Hide all content sections
    for (let i = 1; i <= 4; i++) {
        const content = document.getElementById(`content-${i}`);
        const stepElement = document.getElementById(`step-${i}`);

        if (content) {
            content.style.display = i === step ? 'block' : 'none';
        }

        if (stepElement) {
            stepElement.classList.remove('active', 'completed');
            if (i === step) {
                stepElement.classList.add('active');
            } else if (i < step) {
                stepElement.classList.add('completed');
            }
        }
    }

    // Update step lines
    const stepLines = document.querySelectorAll('.step-line');
    stepLines.forEach((line, index) => {
        line.classList.toggle('completed', index < step - 1);
    });
}

// Generate keywords
async function generateKeywords() {
    const description = document.getElementById('description').value;
    const keywordMessages = document.getElementById('keyword-messages');

    if (!description.trim()) {
        addLog('error', 'Keyword generation failed', 'Description is empty');
        showSnackbar('Please enter a job description first', 'error');
        return;
    }

    addLog('info', 'Generating keywords for job description');

    try {
        keywordMessages.innerHTML = '<div class="loading-small"><div class="loading-spinner"></div><span>Generating keywords...</span></div>';

        const response = await fetch('/generate_keywords', {
            method: 'POST',
            headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
            body: new URLSearchParams({ description })
        });

        const result = await response.json();

        if (result.status === 'success') {
            document.getElementById('keywords').value = result.keywords;
            keywordMessages.innerHTML = '<div class="success-message"><i class="fas fa-check"></i> Keywords generated successfully!</div>';
            showSnackbar('Keywords generated successfully!', 'success');
            addLog('success', 'Keywords generated', result.keywords);
        } else {
            keywordMessages.innerHTML = `<div class="error-message"><i class="fas fa-exclamation-triangle"></i> ${result.message}</div>`;
            showSnackbar('Failed to generate keywords', 'error');
            addLog('error', 'Keyword generation failed', result.message);
        }
    } catch (error) {
        keywordMessages.innerHTML = '<div class="error-message"><i class="fas fa-exclamation-triangle"></i> Error generating keywords</div>';
        showSnackbar('Error: ' + error.message, 'error');
        addLog('error', 'Network error during keyword generation', error.message);
    }
}

// Process resumes
async function processResumes() {
    const description = document.getElementById('description').value;
    const keywords = document.getElementById('keywords').value;
    const requiredFrameworks = document.getElementById('required-frameworks').value;
    const batchSize = document.getElementById('batch-size').value;
    const days = document.getElementById('days').value;
    const topCandidates = document.getElementById('top-candidates').value;
    const resumeLoading = document.getElementById('resume-loading');

    if (!description.trim() || !keywords.trim()) {
        addLog('error', 'Validation failed: Job Description and Keywords are required');
        showSnackbar('Please fill in Job Description and Keywords', 'error');
        return;
    }

    addLog('info', 'Starting resume processing', `Processing ${days} days of emails for ${topCandidates} candidates`);

    try {
        resumeLoading.style.display = 'flex';
        addLog('info', 'Connecting to email server and analyzing resumes...');

        const response = await fetch('/process_resumes', {
            method: 'POST',
            headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
            body: new URLSearchParams({
                description,
                keywords,
                required_frameworks: requiredFrameworks,
                batch_size: batchSize,
                days,
                top_candidates: topCandidates
            })
        });

        const result = await response.json();

        if (result.status === 'success') {
            allCandidates = result.all_candidates || [];
            rejectedCandidates = result.rejected_candidates || [];

            addLog('success', 'Resume processing completed successfully', `Found ${result.candidates.length} top candidates`);
            addLog('info', 'Displaying candidate results and AI analysis');

            displayCandidates(result.candidates);
            displayExplanation(result.explanation);

            goToStep(2);
            showSnackbar('Resumes processed successfully!', 'success');
        } else {
            addLog('error', 'Resume processing failed', result.message);
            document.getElementById('candidates').innerHTML = `<p class="error">${result.message}</p>`;
            showSnackbar('Error: ' + result.message, 'error');
        }
    } catch (error) {
        addLog('error', 'Network error during resume processing', error.message);
        showSnackbar('Error processing resumes: ' + error.message, 'error');
    } finally {
        resumeLoading.style.display = 'none';
        addLog('info', 'Resume processing operation completed');
    }
}

// Display candidates
function displayCandidates(candidates) {
    const candidatesDiv = document.getElementById('candidates');
    candidatesDiv.innerHTML = '';

    candidates.forEach((candidate, index) => {
        const candidateDiv = document.createElement('div');
        candidateDiv.className = 'candidate-profile-card';
        candidateDiv.innerHTML = `
            <div class="profile-header clickable" onclick="toggleProfileDetails(this)">
                <div class="profile-info">
                    <h2 class="candidate-name">${candidate.name}</h2>
                    <div class="contact-info">
                        <div class="contact-item">
                            <i class="fas fa-envelope"></i>
                            <span>${candidate.email}</span>
                        </div>
                        ${candidate.phone ? `
                        <div class="contact-item">
                            <i class="fas fa-phone"></i>
                            <span>${candidate.phone}</span>
                        </div>` : ''}
                        ${candidate.location ? `
                        <div class="contact-item">
                            <i class="fas fa-map-marker-alt"></i>
                            <span>${candidate.location}</span>
                        </div>` : ''}
                    </div>
                </div>
                <div class="profile-header-right">
                    <div class="overall-score">
                        <div class="score-percentage">${(candidate.final_score * 100).toFixed(1)}%</div>
                        <div class="score-label">OVERALL SCORE</div>
                    </div>
                    <div class="expand-indicator">
                        <i class="fas fa-chevron-down"></i>
                    </div>
                </div>
            </div>

            <div class="profile-content collapsed">
                <div class="profile-section">
                    <h3 class="section-title">
                        <i class="fas fa-cogs"></i>
                        Skills (${candidate.skills ? candidate.skills.length : 0})
                    </h3>
                    <div class="skills-grid">
                        ${candidate.skills && candidate.skills.length > 0 ?
                            candidate.skills.map(skill => `<span class="skill-badge">${skill}</span>`).join('')
                            : '<span class="no-data">No skills extracted</span>'
                        }
                    </div>
                </div>

                <div class="profile-section">
                    <h3 class="section-title">
                        <i class="fas fa-briefcase"></i>
                        Experience
                    </h3>
                    <div class="experience-info">
                        <p>${candidate.experience_years} years of professional experience</p>
                    </div>
                </div>

                <div class="profile-section">
                    <h3 class="section-title">
                        <i class="fas fa-graduation-cap"></i>
                        Education
                    </h3>
                    <div class="education-list">
                        ${candidate.education && candidate.education.length > 0 ?
                            candidate.education.map(edu => {
                                const degree = typeof edu === 'object' ? edu.degree : edu;
                                const institution = typeof edu === 'object' ? edu.institution : '';
                                const year = typeof edu === 'object' ? edu.year : '';
                                return `
                                    <div class="education-item">
                                        <div class="degree-name">${degree}</div>
                                        ${institution ? `<div class="institution">${institution}</div>` : ''}
                                        ${year ? `<div class="year">${year}</div>` : ''}
                                    </div>
                                `;
                            }).join('')
                            : '<div class="no-data">No education information available</div>'
                        }
                    </div>
                </div>

                ${candidate.certifications && candidate.certifications.length > 0 ? `
                <div class="profile-section">
                    <h3 class="section-title">
                        <i class="fas fa-certificate"></i>
                        Certifications (${candidate.certifications.length})
                    </h3>
                    <div class="certifications-list">
                        ${candidate.certifications.map(cert => `<div class="certification-item">${cert}</div>`).join('')}
                    </div>
                </div>` : `
                <div class="profile-section">
                    <h3 class="section-title">
                        <i class="fas fa-certificate"></i>
                        Certifications (0)
                    </h3>
                    <div class="no-data">No certifications available</div>
                </div>`}

                <div class="profile-section">
                    <h3 class="section-title">
                        <i class="fas fa-chart-bar"></i>
                        Scoring Breakdown
                    </h3>
                    <div class="scoring-bars">
                        ${(() => {
                            // Create scores breakdown from individual score fields
                            const scores = {
                                'Semantic Similarity': candidate.semantic_similarity || 0,
                                'Skills Matching': candidate.skills_matching || 0,
                                'Experience Level': candidate.experience_level || 0,
                                'Education': candidate.education_score || 0,
                                'Profile Completeness': candidate.profile_completeness || 0,
                                'Bonus Factors': candidate.bonus_factors || 0
                            };

                            return Object.entries(scores).map(([key, value]) => `
                            <div class="score-row">
                                <div class="score-label-text">${key.replace(/_/g, ' ').toUpperCase()}</div>
                                <div class="score-bar-container">
                                    <div class="score-bar-bg">
                                        <div class="score-bar-fill" style="width: ${value * 100}%"></div>
                                    </div>
                                    <div class="score-percentage-text">${(value * 100).toFixed(0)}%</div>
                                </div>
                            </div>
                        `).join('');
                        })()}
                    </div>
                </div>

                <div class="profile-section">
                    <h3 class="section-title">
                        <i class="fas fa-eye"></i>
                        Preview
                    </h3>
                    <div class="resume-preview-text">
                        ${candidate.preview || candidate.name + ' - Experienced professional with ' + (candidate.experience_years || 0) + ' years of experience'}...
                    </div>
                </div>
            </div>
        `;
        candidatesDiv.appendChild(candidateDiv);
    });
}

// Toggle profile details
function toggleProfileDetails(headerElement) {
    const profileCard = headerElement.closest('.candidate-profile-card');
    const profileContent = profileCard.querySelector('.profile-content');
    const expandIndicator = headerElement.querySelector('.expand-indicator i');

    if (profileContent.classList.contains('collapsed')) {
        // Expand
        profileContent.classList.remove('collapsed');
        profileContent.classList.add('expanded');
        expandIndicator.className = 'fas fa-chevron-up';
        headerElement.classList.add('expanded');
    } else {
        // Collapse
        profileContent.classList.remove('expanded');
        profileContent.classList.add('collapsed');
        expandIndicator.className = 'fas fa-chevron-down';
        headerElement.classList.remove('expanded');
    }
}

// Display explanation
function displayExplanation(explanation) {
    const explanationDiv = document.getElementById('explanation');
    if (typeof marked !== 'undefined') {
        explanationDiv.innerHTML = marked.parse(explanation);
    } else {
        explanationDiv.textContent = explanation;
    }
}

// Send interview to all candidates
async function sendInterviewToAll() {
    const candidatesDiv = document.getElementById('candidates');
    const candidates = candidatesDiv.querySelectorAll('.candidate-profile-card');

    if (candidates.length === 0) {
        addLog('warning', 'No candidates to send interviews to');
        showSnackbar('No candidates found', 'error');
        return;
    }

    const position = document.getElementById('interview-position').value;
    const date = document.getElementById('interview-date').value;
    const time = document.getElementById('interview-time').value;
    const location = document.getElementById('interview-location').value;

    // Show progress indicator
    const progressDiv = document.createElement('div');
    progressDiv.className = 'email-progress';
    progressDiv.innerHTML = `
        <div class="loading-modern">
            <div class="loading-spinner"></div>
            <span id="progress-text">Sending interview invitations... (0/${candidates.length})</span>
        </div>
        <div class="progress-details" id="progress-details"></div>
    `;

    // Insert progress indicator after the candidates section
    candidatesDiv.parentNode.insertBefore(progressDiv, candidatesDiv.nextSibling);

    let successCount = 0;
    const progressText = document.getElementById('progress-text');
    const progressDetails = document.getElementById('progress-details');

    addLog('info', 'Starting bulk interview invitations', `Total candidates: ${candidates.length}`);
    showSnackbar('Starting interview invitations...', 'info');

    for (let i = 0; i < candidates.length; i++) {
        const candidateElement = candidates[i];
        const candidateName = candidateElement.querySelector('.candidate-name').textContent;
        const candidateEmail = candidateElement.querySelector('.contact-item .fas.fa-envelope').nextElementSibling.textContent;

        progressText.textContent = `Sending interview invitations... (${i + 1}/${candidates.length})`;

        try {
            await sendInterview(candidateEmail, candidateName, position, date, time, location);
            successCount++;

            // Add success indicator
            const successMsg = document.createElement('div');
            successMsg.className = 'progress-item success';
            successMsg.innerHTML = `<i class="fas fa-check"></i> Sent to ${candidateName} (${candidateEmail})`;
            progressDetails.appendChild(successMsg);
            addLog('success', 'Interview invitation sent', `${candidateName} (${candidateEmail})`);

        } catch (error) {
            console.error(`Failed to send interview to ${candidateEmail}:`, error);

            // Add error indicator
            const errorMsg = document.createElement('div');
            errorMsg.className = 'progress-item error';
            errorMsg.innerHTML = `<i class="fas fa-times"></i> Failed to send to ${candidateName} (${candidateEmail})`;
            progressDetails.appendChild(errorMsg);
            addLog('error', 'Interview invitation failed', `${candidateName} (${candidateEmail}): ${error.message}`);
        }
    }

    // Update final status
    progressText.textContent = `Interview invitations completed (${successCount}/${candidates.length} successful)`;

    // Remove progress indicator after 5 seconds
    setTimeout(() => {
        if (progressDiv.parentNode) {
            progressDiv.parentNode.removeChild(progressDiv);
        }
    }, 5000);

    if (successCount === candidates.length) {
        showSnackbar(`Sent ${successCount}/${candidates.length} interviews`, 'success');
    } else {
        showSnackbar(`Sent ${successCount}/${candidates.length} interviews`, 'warning');
    }
    addLog('info', 'Bulk interview invitation process finished', `${successCount}/${candidates.length} successful`);
}

// Send individual interview
async function sendInterview(email, candidateName, position, date, time, location) {
    const response = await fetch('/send_interview', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({
            email,
            candidate_name: candidateName,
            position,
            date,
            time,
            location
        })
    });

    const result = await response.json();

    if (result.status === 'success') {
        if (!invitedCandidates.find(c => c.email === email)) {
            invitedCandidates.push({ name: candidateName, email, position });
            updateInvitedCandidatesList();
        }
        return result;
    } else {
        throw new Error(result.message);
    }
}

// Send individual interview invitation
async function sendIndividualInterview() {
    const email = document.getElementById('interview-email').value;
    const candidateName = document.getElementById('interview-name').value;
    const position = document.getElementById('interview-position').value;
    const date = document.getElementById('interview-date').value;
    const time = document.getElementById('interview-time').value;
    const location = document.getElementById('interview-location').value;

    if (!email || !candidateName) {
        addLog('error', 'Interview invitation validation failed', 'Email and candidate name are required');
        showSnackbar('Please fill in candidate email and name', 'error');
        return;
    }

    addLog('info', 'Sending interview invitation', `To: ${candidateName} (${email}) for ${position} position`);

    // Show loading indicator
    const loadingDiv = document.getElementById('interview-loading');
    loadingDiv.style.display = 'flex';
    loadingDiv.innerHTML = `
        <div class="loading-spinner"></div>
        <span>Sending interview invitation to ${candidateName}...</span>
    `;

    try {
        await sendInterview(email, candidateName, position, date, time, location);

        addLog('success', 'Interview invitation sent successfully', `${candidateName} (${email})`);

        // Show success confirmation
        loadingDiv.innerHTML = `
            <i class="fas fa-check-circle" style="color: var(--success-500); font-size: 1.2rem;"></i>
            <span>Interview invitation sent successfully to ${candidateName}!</span>
        `;

        // Clear form
        document.getElementById('interview-email').value = '';
        document.getElementById('interview-name').value = '';

        showSnackbar(`Interview invitation sent to ${candidateName}`, 'success');

        // Hide loading indicator after 3 seconds
        setTimeout(() => {
            loadingDiv.style.display = 'none';
        }, 3000);

    } catch (error) {
        addLog('error', 'Interview invitation failed', `${candidateName} (${email}): ${error.message}`);

        // Show error message
        loadingDiv.innerHTML = `
            <i class="fas fa-exclamation-circle" style="color: #ef4444; font-size: 1.2rem;"></i>
            <span>Failed to send invitation to ${candidateName}</span>
        `;

        showSnackbar('Error sending interview: ' + error.message, 'error');

        // Hide loading indicator after 3 seconds
        setTimeout(() => {
            loadingDiv.style.display = 'none';
        }, 3000);
    }
}

// Update invited candidates list
function updateInvitedCandidatesList() {
    const listElement = document.getElementById('invited-candidates-list');
    if (invitedCandidates.length === 0) {
        listElement.innerHTML = '<li>No candidates have been invited yet.</li>';
        return;
    }

    listElement.innerHTML = invitedCandidates.map(candidate => `
        <li class="invited-candidate">
            <strong>${candidate.name}</strong>
            <span>${candidate.email}</span>
        </li>
    `).join('');
}

// Send offer letter
async function sendOffer() {
    const candidateName = document.getElementById('candidate-name').value;
    const candidateEmail = document.getElementById('candidate-email').value;
    const position = document.getElementById('position').value;
    const department = document.getElementById('department').value;
    const startDate = document.getElementById('start-date').value;
    const employmentType = document.getElementById('employment-type').value;
    const location = document.getElementById('location').value;
    const monthlySalary = document.getElementById('monthly-salary').value;
    const benefits = document.getElementById('benefits').value;
    const acceptanceDeadline = document.getElementById('acceptance-deadline').value;

    if (!candidateName || !candidateEmail) {
        addLog('error', 'Offer letter validation failed', 'Candidate name and email are required');
        showSnackbar('Please fill in candidate name and email', 'error');
        return;
    }

    addLog('info', 'Sending job offer', `To: ${candidateName} (${candidateEmail}) for ${position}`);

    // Show loading indicator
    const loadingDiv = document.getElementById('offer-loading');
    loadingDiv.style.display = 'flex';
    loadingDiv.innerHTML = `
        <div class="loading-spinner"></div>
        <span>Generating offer letter for ${candidateName}...</span>
    `;

    try {
        // Update progress
        loadingDiv.innerHTML = `
            <div class="loading-spinner"></div>
            <span>Sending offer letter to ${candidateName}...</span>
        `;

        const response = await fetch('/send_offer', {
            method: 'POST',
            headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
            body: new URLSearchParams({
                candidate_name: candidateName,
                candidate_email: candidateEmail,
                position,
                department,
                start_date: startDate,
                employment_type: employmentType,
                location,
                monthly_salary: monthlySalary,
                benefits,
                acceptance_deadline: acceptanceDeadline
            })
        });

        const result = await response.json();

        if (result.status === 'success') {
            // Show success confirmation
            loadingDiv.innerHTML = `
                <i class="fas fa-check-circle" style="color: var(--success-500); font-size: 1.2rem;"></i>
                <span>Job offer sent successfully to ${candidateName}!</span>
            `;

            showSnackbar(`Job offer sent to ${candidateName}`, 'success');
            addLog('success', 'Job offer sent', `${candidateName} (${candidateEmail})`);

            // Hide loading indicator after 4 seconds
            setTimeout(() => {
                loadingDiv.style.display = 'none';
            }, 4000);
        } else {
            // Show error message
            loadingDiv.innerHTML = `
                <i class="fas fa-exclamation-circle" style="color: #ef4444; font-size: 1.2rem;"></i>
                <span>Failed to send offer to ${candidateName}</span>
            `;

            showSnackbar('Failed to send job offer', 'error');
            addLog('error', 'Job offer sending failed', `${candidateName} (${candidateEmail}): ${result.message}`);

            // Hide loading indicator after 3 seconds
            setTimeout(() => {
                loadingDiv.style.display = 'none';
            }, 3000);
        }
    } catch (error) {
        // Show error message
        loadingDiv.innerHTML = `
            <i class="fas fa-exclamation-circle" style="color: #ef4444; font-size: 1.2rem;"></i>
            <span>Error sending offer to ${candidateName}</span>
        `;

        showSnackbar('Error sending job offer: ' + error.message, 'error');
        addLog('error', 'Network error sending job offer', `${candidateName} (${candidateEmail}): ${error.message}`);

        // Hide loading indicator after 3 seconds
        setTimeout(() => {
            loadingDiv.style.display = 'none';
        }, 3000);
    }
}

// Send rejection emails
async function sendRejectionEmails() {
    if (rejectedCandidates.length === 0) {
        addLog('warning', 'No rejected candidates to email');
        showSnackbar('No candidates to send rejection emails to', 'info');
        return;
    }

    const position = document.getElementById('interview-position').value || 'Data Scientist';

    // Create progress indicator
    const progressDiv = document.createElement('div');
    progressDiv.className = 'email-progress';
    progressDiv.innerHTML = `
        <div class="loading-modern">
            <div class="loading-spinner"></div>
            <span id="rejection-progress-text">Sending rejection emails to ${rejectedCandidates.length} candidates...</span>
        </div>
        <div class="progress-details" id="rejection-progress-details">
            ${rejectedCandidates.map(candidate => `
                <div class="progress-item pending">
                    <i class="fas fa-clock"></i> Queued: ${candidate.name} (${candidate.email})
                </div>
            `).join('')}
        </div>
    `;

    // Insert progress indicator in the candidates section
    const candidatesDiv = document.getElementById('candidates');
    candidatesDiv.parentNode.insertBefore(progressDiv, candidatesDiv.nextSibling);

    addLog('info', 'Sending bulk rejection emails', `Count: ${rejectedCandidates.length}`);
    showSnackbar(`Sending rejection emails to ${rejectedCandidates.length} candidates...`, 'info');

    try {
        const response = await fetch('/send_rejection', {
            method: 'POST',
            headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
            body: new URLSearchParams({
                rejected_candidates: JSON.stringify(rejectedCandidates),
                position: position
            })
        });

        const result = await response.json();
        const progressText = document.getElementById('rejection-progress-text');
        const progressDetails = document.getElementById('rejection-progress-details');

        if (result.status === 'success') {
            progressText.textContent = `Rejection emails completed (${result.sent_count}/${rejectedCandidates.length} successful)`;

            // Update all items to success
            const progressItems = progressDetails.querySelectorAll('.progress-item');
            progressItems.forEach((item, index) => {
                if (index < result.sent_count) {
                    item.className = 'progress-item success';
                    item.querySelector('i').className = 'fas fa-check';
                } else {
                    item.className = 'progress-item error';
                    item.querySelector('i').className = 'fas fa-times';
                }
            });

            showSnackbar(`Rejection emails sent to ${result.sent_count} candidate(s)`, 'success');
            addLog('success', 'Bulk rejection emails sent', `${result.sent_count}/${rejectedCandidates.length} successful`);
        } else {
            progressText.textContent = 'Some rejection emails failed to send';
            showSnackbar('Failed to send some rejection emails', 'warning');
            addLog('warning', 'Bulk rejection emails partially failed', `${result.sent_count}/${rejectedCandidates.length} sent`);
        }

        // Remove progress indicator after 5 seconds
        setTimeout(() => {
            if (progressDiv.parentNode) {
                progressDiv.parentNode.removeChild(progressDiv);
            }
        }, 5000);

    } catch (error) {
        const progressText = document.getElementById('rejection-progress-text');
        if (progressText) {
            progressText.textContent = 'Error sending rejection emails';
        }

        showSnackbar('Error sending rejection emails: ' + error.message, 'error');
        addLog('error', 'Network error sending bulk rejection emails', error.message);

        // Remove progress indicator after 3 seconds
        setTimeout(() => {
            if (progressDiv.parentNode) {
                progressDiv.parentNode.removeChild(progressDiv);
            }
        }, 3000);
    }
}

// Reset form
function resetForm() {
    // Reset all form fields to defaults
    document.getElementById('description').value = 'Data Scientist position requiring expertise in Python, machine learning, and data analysis. Must have experience with TensorFlow, PyTorch, scikit-learn, and 3+ years of industry experience. Strong communication skills and ability to work in a team.';
    document.getElementById('keywords').value = 'python, machine learning, data science, tensorflow, pytorch, scikit-learn, deep learning, ai';
    document.getElementById('required-frameworks').value = 'tensorflow, pytorch, scikit-learn';
    document.getElementById('batch-size').value = '100';
    document.getElementById('days').value = '7';
    document.getElementById('top-candidates').value = '2';

    // Clear results
    document.getElementById('candidates').innerHTML = '';
    document.getElementById('explanation').innerHTML = '';
    document.getElementById('keyword-messages').innerHTML = '';

    // Reset to step 1
    goToStep(1);

    // Clear data arrays
    allCandidates = [];
    rejectedCandidates = [];
    invitedCandidates = [];
    updateInvitedCandidatesList();

    addLog('info', 'System reset');
    showSnackbar('System reset successfully', 'success');
}

// Initialize the application
document.addEventListener('DOMContentLoaded', function() {
    // Initialize theme
    const savedTheme = localStorage.getItem('theme') || 'light';
    document.documentElement.setAttribute('data-theme', savedTheme);
    const themeText = document.getElementById('theme-text');
    if (themeText) {
        themeText.textContent = savedTheme === 'light' ? 'Dark' : 'Light';
    }

    // Add click handlers to stepper steps
    for (let i = 1; i <= 4; i++) {
        const stepElement = document.getElementById(`step-${i}`);
        if (stepElement) {
            stepElement.addEventListener('click', () => goToStep(i));
            stepElement.addEventListener('keydown', (e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    goToStep(i);
                }
            });
        }
    }

    // Initialize logging system
    initializeLogButtons();
    addLog('success', 'HR Agent Suite initialized successfully', 'All systems ready');

    // Initialize with step 1
    goToStep(1);

    showSnackbar('HR Agent Suite loaded successfully', 'success');
});