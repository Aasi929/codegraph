from services.user import get_user
from utils.logger import log

def run():
    user = get_user(42)
    log(f"Loaded user: {user}")
    return user

if __name__ == "__main__":
    run()
