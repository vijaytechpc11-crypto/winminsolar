# 🚀 Deployment Guide: Winmin Solar App on cPanel

Use this guide to deploy your Flask application to a shared hosting environment using **cPanel**.

## Prerequisites
- **cPanel Access** provided by your hosting provider.
- **Python Support**: Your hosting plan must support Python apps (Look for "Setup Python App" in cPanel).
- **Domain/Subdomain** pointed to your hosting.

---

## Step 1: Prepare Your Application Locally
Before uploading, ensure your project is ready:

1.  **Requirements File**: Ensure `requirements.txt` is present.
2.  **Passenger WSGI File**: Create a file named `passenger_wsgi.py` in your project root with the following content:
    ```python
    from run import app as application
    ```
    *(This tells the cPanel server how to start your specific app)*.

---

## Step 2: Create Python Application in cPanel

1.  Log in to **cPanel**.
2.  Search for and click **"Setup Python App"** under the *Software* section.
3.  Click **"Create Application"**.
4.  **Configure the settings**:
    -   **Python Version**: Select **3.8** or newer (match your local version if possible).
    -   **Application Root**: `winmin_solar` (This is the folder name where files will live).
    -   **Application URL**: Select your domain (e.g., `winminsolar.com`).
    -   **Application Startup File**: `passenger_wsgi.py` (leave blank if it asks for a path, just ensure the file exists later).
    -   **Application Entry Point**: `application` (This matches the variable inside `passenger_wsgi.py`).
5.  Click **Create**.

---

## Step 3: Upload Files

1.  Go to **File Manager** in cPanel.
2.  Navigate to the folder you defined in **Application Root** (e.g., `/home/username/winmin_solar`).
    -   *Note: This might be inside `public_html` or on the same level as `public_html` depending on your host. Follow the path shown in the Python App setup page.*
3.  **Upload** all your project files:
    -   `final calculation/` contents (the inner folder with `routes.py`, `models.py`, `templates/`, `static/`, etc.).
    -   **Important**: Upload `requirements.txt` and the new `passenger_wsgi.py`.
    -   *Do NOT upload `venv`, `__pycache__`, or `.git` folders.*

---

## Step 4: Install Dependencies

1.  Go back to **Setup Python App** in cPanel.
2.  Find your application and click the **Edit (Pencil)** icon.
3.  Scroll down to the **"Configuration files"** section.
4.  In the field, type `requirements.txt` and click **Add**.
5.  Once added, click the **"Run Pip Install"** button next to it.
    -   *This will install Flask and other libraries on the server.*

---

## Step 5: Configure Environment Variables

For security, do not hardcode passwords in your files.

1.  In the **Setup Python App** dashboard (Editing your app).
2.  Scroll to **"Environment variables"**.
3.  Click **Add Variable** and enter:
    -   **Name**: `SECRET_KEY`, **Value**: (A long random string)
    -   **Name**: `ADMIN_USER`, **Value**: `admin`
    -   **Name**: `ADMIN_PASSWORD`, **Value**: (Your secure password)
4.  Click **Save**.

---

## Step 6: Restart and Test

1.  Scroll to the top of the **Setup Python App** page.
2.  Click the **Restart** button.
3.  Visit your domain (e.g., `winminsolar.com`).

**Troubleshooting:**
-   **Internal Server Error?**: Check the error logs in cPanel (usually a file named `stderr.log` in your app directory).
-   **Static Files Missing?**: You might need to move the contents of your `static` folder to `public_html/static` or create a symlink if CSS/Images aren't loading.
    -   *Common cPanel Fix*: Manually copy the `static` folder to `public_html/` if the app is served from a non-public directory.

---

## 🎉 Done!
Your secure Flask application is now live on cPanel.
