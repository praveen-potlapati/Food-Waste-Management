// static/js/main.js
// This file contains GLOBAL JavaScript for the entire site.

document.addEventListener("DOMContentLoaded", function() {

    // ==========================================================
    // SECTION 1: GLOBAL SITE-WIDE LOGIC
    // ==========================================================

    // --- Logic for Logged-In Sidebar Toggle ---
    const menuToggle = document.getElementById("menu-toggle");
    if (menuToggle) {
        menuToggle.addEventListener("click", function(e) {
            e.preventDefault();
            document.getElementById("wrapper").classList.toggle("toggled");
        });
    }

    // --- Logic for Public Navbar Effects ---
    const publicNavbar = document.querySelector('nav.navbar.fixed-top');
    if (publicNavbar) {
        // Add a shadow effect on scroll
        window.addEventListener('scroll', function() {
            if (window.scrollY > 10) {
                publicNavbar.classList.add('navbar-scrolled');
            } else {
                publicNavbar.classList.remove('navbar-scrolled');
            }
        });
    }

    // --- Logic to auto-close mobile navbar after a link click ---
    const navbarToggler = document.querySelector('.navbar-toggler');
    const navbarCollapse = document.querySelector('.navbar-collapse');
    if (navbarToggler && navbarCollapse) {
        navbarCollapse.querySelectorAll('.nav-link').forEach(link => {
            link.addEventListener('click', () => {
                if (navbarCollapse.classList.contains('show')) {
                    navbarToggler.click();
                }
            });
        });
    }

    // --- Initialize Bootstrap Tooltips everywhere on the site ---
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    var tooltipList = tooltipTriggerList.map(function (tooltipTriggerEl) {
      return new bootstrap.Tooltip(tooltipTriggerEl);
    });


    // ==========================================================
    // SECTION 2: PAGE-SPECIFIC LOGIC (Guarded Execution)
    // ==========================================================

    // --- Universal Counter Animation Function ---
    // This function will be called by the specific page sections below.
    const animateCounter = (element) => {
        const target = parseInt(element.getAttribute('data-target') || element.textContent, 10);
        if (isNaN(target) || element.classList.contains('is-animated')) return;
        
        element.classList.add('is-animated');
        element.textContent = '0';
        const duration = 2000;
        const increment = target / (duration / 16);
        let current = 0;

        const timer = setInterval(() => {
            current += increment;
            if (current >= target) {
                element.textContent = target.toLocaleString();
                clearInterval(timer);
            } else {
                element.textContent = Math.floor(current).toLocaleString();
            }
        }, 16);
    };

    // --- Logic for "About Us" Page Stats ---
    // This script ONLY runs if it finds the '#about-stats-container' ID.
    const aboutStatsContainer = document.getElementById('about-stats-container');
    if (aboutStatsContainer) {
        const counters = aboutStatsContainer.querySelectorAll('h2[data-target]');
        const observer = new IntersectionObserver((entries) => {
            if (entries[0].isIntersecting) {
                counters.forEach(animateCounter);
                observer.unobserve(aboutStatsContainer); // Animate only once
            }
        }, { threshold: 0.5 });
        observer.observe(aboutStatsContainer);
    }

    // --- Logic for Homepage Stat Cards ---
    // This script ONLY runs if it finds '.stat-card' elements.
    const homeStatCards = document.querySelectorAll('.stat-card .stat-value');
    if (homeStatCards.length > 0) {
         const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    animateCounter(entry.target);
                    observer.unobserve(entry.target);
                }
            });
        }, { threshold: 0.5 });
        homeStatCards.forEach(card => observer.observe(card));
    }


    // --- Logic for Admin Notification Polling ---
    // This script ONLY runs if it finds the '#notification-bell-container'.
    const notificationBell = document.getElementById('notification-bell-container');
    if (notificationBell) {
        const notificationCountBadge = document.getElementById('notification-count');
        const notificationList = document.getElementById('notification-list');

        function fetchNotifications() {
            fetch('/get_notifications')
                .then(response => response.json())
                .then(data => {
                    // Update the badge count
                    if (data.count > 0) {
                        notificationCountBadge.textContent = data.count;
                        notificationCountBadge.style.display = 'inline-block';
                    } else {
                        notificationCountBadge.style.display = 'none';
                    }
                    // Populate the dropdown
                    notificationList.innerHTML = '';
                    if (data.notifications.length > 0) {
                        data.notifications.forEach(noti => {
                            const listItem = document.createElement('li');
                            let icon = 'fa-gift';
                            if (noti.notification_type === 'emergency_request') icon = 'fa-exclamation-triangle text-danger';
                            if (noti.notification_type === 'new_user') icon = 'fa-user-plus text-info';
                            listItem.innerHTML = `<a class="dropdown-item" href="#"><i class="fas ${icon} me-2"></i>${noti.message}</a>`;
                            notificationList.appendChild(listItem);
                        });
                    } else {
                        notificationList.innerHTML = '<li><a class="dropdown-item text-muted" href="#">No new notifications</a></li>';
                    }
                })
                .catch(error => console.error('Error fetching notifications:', error));
        }

        fetchNotifications();
        setInterval(fetchNotifications, 30000); // Poll every 30 seconds
    }

}); // --- End of DOMContentLoaded ---


// In static/js/main.js

    // --- USER NOTIFICATION POLLING ---
    const userNotificationBell = document.getElementById('user-notification-bell');
    if (userNotificationBell) {
        const countBadge = document.getElementById('user-notification-count');
        const notificationList = document.getElementById('user-notification-list');

        function fetchUserNotifications() {
            fetch('/get_user_notifications')
                .then(response => response.json())
                .then(data => {
                    if (data.count > 0) {
                        countBadge.textContent = data.count;
                        countBadge.style.display = 'inline-block';
                    } else {
                        countBadge.style.display = 'none';
                    }

                    notificationList.innerHTML = '';
                    if (data.notifications.length > 0) {
                        data.notifications.forEach(noti => {
                            let icon = 'fa-info-circle text-info';
                            if (noti.notification_type === 'new_donation') {
                                icon = 'fa-gift text-success';
                            }
                            const listItem = document.createElement('li');
                            // Link to the browse page for new donations
                            listItem.innerHTML = `<a class="dropdown-item" href="{{ url_for('browse_donations') }}"><i class="fas ${icon} me-2"></i>${noti.message}</a>`;
                            notificationList.appendChild(listItem);
                        });
                    } else {
                        notificationList.innerHTML = '<li><a class="dropdown-item text-muted" href="#">No new notifications</a></li>';
                    }
                })
                .catch(error => console.error('Error fetching user notifications:', error));
        }

        fetchUserNotifications();
        setInterval(fetchUserNotifications, 30000); // Poll every 30 seconds
    }