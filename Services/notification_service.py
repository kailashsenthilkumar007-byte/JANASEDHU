"""
JANASETU - Notification Service

Handles creation of user notifications.
"""


from datetime import datetime


def create_notification(db, user_id, message, link=""):
    """
    Create and save a notification.

    Parameters:
        db: Active SQLite database connection
        user_id: ID of the notification receiver
        message: Notification message
        link: Optional destination URL

    Returns:
        ID of the newly created notification
    """

    if not user_id:
        raise ValueError("A valid user ID is required.")

    if not message or not message.strip():
        raise ValueError("Notification message cannot be empty.")

    cursor = db.execute(
        """
        INSERT INTO notifications
        (user_id, message, link, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (
            user_id,
            message.strip(),
            link,
            datetime.now().isoformat()
        )
    )

    db.commit()

    return cursor.lastrowid