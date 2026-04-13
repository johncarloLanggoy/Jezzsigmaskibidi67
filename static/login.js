// Create floating particles
function createParticles() {
  const particlesContainer = document.getElementById('particles');
  for (let i = 0; i < 50; i++) {
    const particle = document.createElement('div');
    particle.classList.add('particle');
    const size = Math.random() * 5 + 2;
    particle.style.width = `${size}px`;
    particle.style.height = `${size}px`;
    particle.style.left = `${Math.random() * 100}%`;
    particle.style.top = `${Math.random() * 100}%`;
    particle.style.animationDelay = `${Math.random() * 15}s`;
    particle.style.animationDuration = `${Math.random() * 10 + 10}s`;
    particlesContainer.appendChild(particle);
  }
}
createParticles();

const saved = localStorage.getItem('rememberedUser');
if (saved) {
  document.getElementById('username').value = saved;
  document.getElementById('rememberMe').checked = true;
}

let countdownInterval = null;

function toggleEye(inputId, btn) {
  const input = document.getElementById(inputId);
  const isHidden = input.type === 'password';
  input.type = isHidden ? 'text' : 'password';
  btn.innerHTML = isHidden
    ? `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/><path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/><line x1="1" y1="1" x2="23" y2="23"/></svg>`
    : `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>`;
}

function startCountdown(seconds) {
  const cd = document.getElementById('countdown');
  const btn = document.getElementById('loginBtn');
  cd.style.display = 'block';
  btn.disabled = true;
  btn.style.opacity = '0.5';

  clearInterval(countdownInterval);
  let rem = seconds;
  const tick = () => {
    const m = Math.floor(rem / 60), s = rem % 60;
    cd.textContent = `🔒 Account locked — ${m}m ${String(s).padStart(2,'0')}s remaining`;
    if (rem <= 0) {
      clearInterval(countdownInterval);
      cd.style.display = 'none';
      btn.disabled = false;
      btn.style.opacity = '';
    }
    rem--;
  };
  tick();
  countdownInterval = setInterval(tick, 1000);
}

function showRedirectOverlay() {
  const overlay = document.createElement('div');
  overlay.className = 'redirect-overlay';
  overlay.innerHTML = `
    <div class="redirect-content">
      <h3 style="color: #38bdf8; margin-bottom: 15px;">✓ Login Successful!</h3>
      <p style="color: #94a3b8; margin-bottom: 20px;">Welcome back! Redirecting to home...</p>
      <div class="redirect-spinner"></div>
    </div>
  `;
  document.body.appendChild(overlay);
  
  // Remove overlay after redirect
  setTimeout(() => {
    if (overlay && overlay.parentNode) {
      overlay.remove();
    }
  }, 1500);
}

async function handleLogin() {
  const username = document.getElementById('username').value.trim();
  const password = document.getElementById('password').value;
  const remember = document.getElementById('rememberMe').checked;
  const msg = document.getElementById('message');
  const btn = document.getElementById('loginBtn');
  const btnText = document.getElementById('btnText');
  
  const show = (text, type) => { 
    msg.textContent = text; 
    msg.className = 'message show ' + type; 
    setTimeout(() => {
      msg.classList.remove('show');
    }, 5000);
  };

  if (!username || !password) return show('Please fill in all fields.', 'error');

  // Show loading state
  btnText.innerHTML = 'Signing in... <span class="loading"></span>';
  btn.disabled = true;

  try {
    const res = await fetch('/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password })
    });
    const data = await res.json();
    
    // Reset button
    btnText.innerHTML = 'Sign in';
    btn.disabled = false;
    
    show(data.message, data.success ? 'success' : 'error');

    if (data.locked && data.remaining) {
      startCountdown(data.remaining);
    }

    if (data.success) {
      // Save remember me
      if (remember) {
        localStorage.setItem('rememberedUser', username);
      } else {
        localStorage.removeItem('rememberedUser');
      }
      
      // Store username in both storage types
      localStorage.setItem('username', username);
      sessionStorage.setItem('username', username);
      
      // Store JWT token in both storage types
      if (data.token) {
        sessionStorage.setItem('jwt_token', data.token);
        localStorage.setItem('jwt_token', data.token);
      }
      
      // Show redirect overlay with success animation
      showRedirectOverlay();
      
      // Add success animation to card
      const card = document.querySelector('.card');
      card.style.animation = 'none';
      card.offsetHeight;
      card.style.animation = 'slideUpFade 0.6s cubic-bezier(0.34, 1.2, 0.64, 1)';
      
      // Redirect to HOME PAGE (index)
      setTimeout(() => {
        window.location.href = '/';
      }, 1500);
    }
  } catch (error) {
    console.error('Login error:', error);
    btnText.innerHTML = 'Sign in';
    btn.disabled = false;
    show('Something went wrong. Please try again.', 'error');
  }
}

// Also allow Enter key submission
document.addEventListener('keydown', e => { 
  if (e.key === 'Enter') handleLogin(); 
});

// Add input animation effects
const inputs = document.querySelectorAll('input');
inputs.forEach(input => {
  input.addEventListener('focus', () => {
    input.parentElement.style.transform = 'scale(1.02)';
  });
  input.addEventListener('blur', () => {
    input.parentElement.style.transform = 'scale(1)';
  });
});