# 🚀 Deployment Guide: Winmin Solar App on Ubuntu

Use this guide to deploy your Flask application to an Ubuntu server with a custom domain and HTTPS security.

## Prerequisites
- An Ubuntu Server (20.04 or 22.04 recommended).
- A Domain Name (e.g., `winminsolar.com`) pointing to your server's IP address (A Record).
- Root or Sudo access to the server.

---

## Step 1: Server Setup
SSH into your Ubuntu server and update the system.

```bash
ssh username@your_server_ip
sudo apt update && sudo apt upgrade -y
sudo apt install python3-pip python3-venv nginx git -y
```

## Step 2: Transfer Application Code
You can use **FileZilla**, **SCP**, or **Git** to get your code onto the server.
**Recommended Path**: `/var/www/winmin_solar`

```bash
# Create directory
sudo mkdir -p /var/www/winmin_solar
sudo chown -R $USER:$USER /var/www/winmin_solar
```

Upload your project files (everything inside `final calculation`) to this folder.
*Ensure `run.py`, `app_init.py`, `requirements.txt` are in the root of `/var/www/winmin_solar`.*

## Step 3: Python Environment Setup

```bash
cd /var/www/winmin_solar

# Create Virtual Environment
python3 -m venv venv

# Activate and Install Dependencies
source venv/bin/activate
pip install -r requirements.txt
```

## Step 4: Configure Environment Variables
Create a `.env` file for production secrets.

```bash
nano .env
```

**Paste the following (Change values!):**
```ini
SECRET_KEY=CHANGE_THIS_TO_A_LONG_RANDOM_STRING_PRODUCTION
ADMIN_USER=admin
ADMIN_PASSWORD=YourSecureAdminPassword
```
*Save and Exit (Ctrl+O, Enter, Ctrl+X).*

## Step 5: Test Gunicorn
Check if the app runs with Gunicorn (The WSGI server).
*Note: We point to `run:app` because your `run.py` initializes the `app`.*

```bash
# Allow port 5055 temporarily if firewalled, or just test locally
gunicorn --bind 0.0.0.0:5055 run:app
```
*If it prints "Listening at...", press `Ctrl+C` to stop. It works.*

## Step 6: Create Systemd Service
Keep the app running in the background automatically.

```bash
sudo nano /etc/systemd/system/winmin.service
```

**Paste the following (Update `User` to your ubuntu username):**

```ini
[Unit]
Description=Gunicorn instance to serve Winmin Solar App
After=network.target

[Service]
User=ubuntu
Group=www-data
WorkingDirectory=/var/www/winmin_solar
Environment="PATH=/var/www/winmin_solar/venv/bin"
EnvironmentFile=/var/www/winmin_solar/.env
ExecStart=/var/www/winmin_solar/venv/bin/gunicorn --workers 3 --bind unix:winmin.sock -m 007 run:app

[Install]
WantedBy=multi-user.target
```

**Start and Enable the Service:**
```bash
sudo systemctl start winmin
sudo systemctl enable winmin
sudo systemctl status winmin
# You should see "active (running)"
```

## Step 7: Configure Nginx (Reverse Proxy)
Nginx will handle the domain and forward traffic to your app securely.

```bash
sudo nano /etc/nginx/sites-available/winmin
```

**Paste the configuration:**

```nginx
server {
    listen 80;
    server_name winminsolarquotation.aagasoftsystems.space;

    location / {
        include proxy_params;
        proxy_pass http://unix:/var/www/winmin_solar/winmin.sock;
    }

    # Serve static files directly for performance
    location /static {
        alias /var/www/winmin_solar/static;
    }
}
```

**Enable the Site:**
```bash
sudo ln -s /etc/nginx/sites-available/winmin /etc/nginx/sites-enabled
sudo nginx -t  # Check for errors
sudo systemctl restart nginx
```

## Step 8: Setup SSL (HTTPS)
Secure your domain with a free Let's Encrypt certificate.

```bash
# Install Certbot
sudo apt install certbot python3-certbot-nginx -y

# Obtain Certificate
sudo certbot --nginx -d winminsolarquotation.aagasoftsystems.space
```
*Follow the prompts (Enter email, Agree to terms, Select Redirect HTTP to HTTPS).*

---

## 🎉 Done!
Your application is now live at **https://winminsolarquotation.aagasoftsystems.space**.
- **Admin Panel**: https://winminsolarquotation.aagasoftsystems.space/login (Login with credentials set in Step 4).
- **Logs**: If issues arise, check logs with: `sudo journalctl -u winmin -f`

## 🔒 Security Features (Enabled)
Your application now includes enterprise-grade security features:
1.  **CSRF Protection**: All forms are secured against Cross-Site Request Forgery.
2.  **Rate Limiting**:
    - **Login**: Max 5 attempts per minute.
    - **Admin Actions**: Protected against spam/abuse.
3.  **Security Headers**: Automated headers (HSTS, etc.) via Talisman.
    - *Note*: If running locally without HTTPS, some headers are relaxed, but in production (behind Nginx with SSL), they provide maximum protection.
