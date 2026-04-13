// Toggle sidebar collapse (hide/show)
function toggleSidebar() {
  const sidebar = document.getElementById('sidebar');
  const main = document.getElementById('mainContent');
  const toggleBtn = document.querySelector('.toggle-sidebar');
  
  sidebar.classList.toggle('collapsed');
  main.classList.toggle('expanded');
  
  // Change arrow direction
  if (sidebar.classList.contains('collapsed')) {
    toggleBtn.innerHTML = '▶';
  } else {
    toggleBtn.innerHTML = '◀';
  }
}

// Mobile sidebar toggle
function toggleMobileSidebar() {
  const sidebar = document.getElementById('sidebar');
  sidebar.classList.toggle('mobile-open');
}

// Close mobile sidebar when clicking outside
document.addEventListener('click', function(event) {
  const sidebar = document.getElementById('sidebar');
  const mobileBtn = document.querySelector('.mobile-menu-btn');
  if (window.innerWidth <= 768) {
    if (sidebar && mobileBtn && !sidebar.contains(event.target) && !mobileBtn.contains(event.target)) {
      sidebar.classList.remove('mobile-open');
    }
  }
});

// Show logout confirmation modal
function showLogoutModal() {
  const overlay = document.createElement('div');
  overlay.className = 'modal-overlay';
  
  overlay.innerHTML = `
    <div class="modal-popup">
      <div class="modal-icon">🚪</div>
      <h3>Logout Confirmation</h3>
      <p>Are you sure you want to logout? You'll need to sign in again to access your dashboard.</p>
      <div class="modal-buttons">
        <button class="modal-btn modal-btn-cancel" onclick="closeModal()">Cancel</button>
        <button class="modal-btn modal-btn-logout" onclick="confirmLogout()">Yes, Logout</button>
      </div>
    </div>
  `;
  
  document.body.appendChild(overlay);
  
  overlay.addEventListener('click', (e) => {
    if (e.target === overlay) {
      closeModal();
    }
  });
  
  const escHandler = (e) => {
    if (e.key === 'Escape') {
      closeModal();
      document.removeEventListener('keydown', escHandler);
    }
  };
  document.addEventListener('keydown', escHandler);
}

// Close modal function
function closeModal() {
  const overlay = document.querySelector('.modal-overlay');
  if (overlay) {
    overlay.remove();
  }
}

// Confirm logout function
async function confirmLogout() {
  closeModal();
  
  try {
    await fetch('/logout');
    sessionStorage.clear();
    localStorage.removeItem('rememberedUser');
    localStorage.removeItem('username');
    localStorage.removeItem('jwt_token');
    window.location.href = '/';
  } catch (error) {
    console.error('Logout error:', error);
    sessionStorage.clear();
    localStorage.removeItem('rememberedUser');
    localStorage.removeItem('username');
    localStorage.removeItem('jwt_token');
    window.location.href = '/';
  }
}

// Toggle Dashboard Dropdown
function toggleDashboardDropdown(event) {
  if (event) event.stopPropagation();
  const dropdownContent = document.getElementById('dropdownContent');
  const dropdownArrow = document.getElementById('dropdownArrow');
  
  if (dropdownContent && dropdownArrow) {
    dropdownContent.classList.toggle('show');
    dropdownArrow.classList.toggle('rotated');
  }
}

// Scroll to section function
function scrollToSection(sectionId) {
  const element = document.getElementById(sectionId);
  if (element) {
    const offset = 80;
    const elementPosition = element.getBoundingClientRect().top;
    const offsetPosition = elementPosition + window.pageYOffset - offset;
    
    window.scrollTo({
      top: offsetPosition,
      behavior: 'smooth'
    });
  }
  
  // Close mobile sidebar if open
  if (window.innerWidth <= 768) {
    const sidebar = document.getElementById('sidebar');
    if (sidebar) {
      sidebar.classList.remove('mobile-open');
    }
  }
}

// Initialize dropdown to be open by default on desktop
document.addEventListener('DOMContentLoaded', function() {
  const dropdownContent = document.getElementById('dropdownContent');
  const dropdownArrow = document.getElementById('dropdownArrow');
  if (dropdownContent && dropdownArrow && window.innerWidth > 768) {
    dropdownContent.classList.add('show');
    dropdownArrow.classList.add('rotated');
  }
});

// Close dropdown when clicking outside on mobile
document.addEventListener('click', function(event) {
  const dropdownContainer = document.querySelector('.dropdown-container');
  const dropdownContent = document.getElementById('dropdownContent');
  const dropdownArrow = document.getElementById('dropdownArrow');
  
  if (dropdownContainer && !dropdownContainer.contains(event.target) && window.innerWidth <= 768) {
    if (dropdownContent && dropdownContent.classList.contains('show')) {
      dropdownContent.classList.remove('show');
      if (dropdownArrow) dropdownArrow.classList.remove('rotated');
    }
  }
});