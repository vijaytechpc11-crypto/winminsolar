from app_init import create_app
from dotenv import load_dotenv

load_dotenv()

app = create_app()

if __name__ == '__main__':
    # Production Note: Debug must be False for public hosting
    app.run(host='0.0.0.0', port=5055, debug=False)
