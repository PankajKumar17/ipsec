// Login functionality
document.addEventListener('DOMContentLoaded', function() {
    const loginForm = document.getElementById('login-form');
    const errorMessage = document.getElementById('error-message');
    const loginBtn = document.getElementById('login-btn');
    const spinner = document.getElementById('spinner');
    const btnText = document.querySelector('.btn-text');
    
    // Check if already logged in
    const token = localStorage.getItem('access_token');
    if (token) {
        window.location.href = '/';
    }
    
    loginForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const username = document.getElementById('username').value;
        const password = document.getElementById('password').value;
        
        // Disable button and show spinner
        loginBtn.disabled = true;
        spinner.style.display = 'inline-block';
        btnText.textContent = 'Logging in...';
        errorMessage.classList.remove('show');
        
        try {
            const response = await fetch('/api/v1/auth/login', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ username, password })
            });
            
            const data = await response.json();
            
            if (response.ok && data.status === 'success') {
                // Store tokens
                localStorage.setItem('access_token', data.access_token);
                localStorage.setItem('refresh_token', data.refresh_token);
                localStorage.setItem('user', JSON.stringify(data.user));
                
                // Show success and redirect
                btnText.textContent = 'Success! Redirecting...';
                setTimeout(() => {
                    window.location.href = '/';
                }, 500);
            } else {
                // Show error
                showError(data.message || 'Login failed. Please try again.');
                resetButton();
            }
        } catch (error) {
            console.error('Login error:', error);
            showError('Network error. Please check your connection.');
            resetButton();
        }
    });
    
    function showError(message) {
        errorMessage.textContent = message;
        errorMessage.classList.add('show');
    }
    
    function resetButton() {
        loginBtn.disabled = false;
        spinner.style.display = 'none';
        btnText.textContent = 'Login';
    }
});
