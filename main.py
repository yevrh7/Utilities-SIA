from app.database.connection import init_db
from app.ui.login_view import LoginWindow
from app.ui.dashboard_view import DashboardWindow


def main():
    # 1. Initialize SQLite tables
    init_db()

    # 2. Run Login -> Dashboard lifecycle loop
    while True:
        login = LoginWindow()
        login.mainloop()

        if login.authenticated_user is None:
            break

        user_id, username = login.authenticated_user
        dash = DashboardWindow(user_id=user_id, username=username)
        dash.mainloop()

        if not dash.logged_out:
            break


if __name__ == "__main__":
    main()