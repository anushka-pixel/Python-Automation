SERVER = "YOUR_SERVER_NAME"
DATABASE = "YOUR_DATABASE_NAME"
USERNAME = "YOUR_USERNAME"
PASSWORD = "YOUR_PASSWORD"

from config import SERVER, DATABASE, USERNAME, PASSWORD
```

Then open your `.gitignore` file in the repo, click the pencil to edit it, and add this line at the bottom:
```
config.py