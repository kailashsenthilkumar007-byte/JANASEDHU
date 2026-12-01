/* =========================================
   JANASETU - NOTIFICATION SYSTEM
   ========================================= */

document.addEventListener("DOMContentLoaded", function () {

    const notificationList = document.querySelector(
        ".notification-list"
    );

    const notificationCount = document.querySelector(
        ".notifications-heading span"
    );

    // Do nothing if the notifications page is not open
    if (!notificationList) return;

    let lastNotificationCount = notificationList.querySelectorAll(
        ".notification-card"
    ).length;

    async function refreshNotifications() {

        // Avoid unnecessary requests when the tab is hidden
        if (document.hidden) return;

        try {
            const response = await fetch(
                "/api/notifications",
                {
                    method: "GET",
                    headers: {
                        "Accept": "application/json"
                    },
                    credentials: "same-origin"
                }
            );

            if (!response.ok) return;

            const data = await response.json();

            if (!Array.isArray(data.notifications)) return;

            const notifications = data.notifications;

            // Update count
            if (notificationCount) {
                notificationCount.textContent =
                    `${notifications.length} Notifications`;
            }

            // Update list only when new notifications arrive
            if (notifications.length > lastNotificationCount) {
                window.location.reload();
            }

            lastNotificationCount = notifications.length;

        } catch (error) {
            console.error(
                "JANASETU notification refresh failed:",
                error
            );
        }
    }

    // Refresh every 30 seconds
    setInterval(refreshNotifications, 30000);

    // Refresh when the user returns to the tab
    document.addEventListener("visibilitychange", function () {
        if (!document.hidden) {
            refreshNotifications();
        }
    });

});