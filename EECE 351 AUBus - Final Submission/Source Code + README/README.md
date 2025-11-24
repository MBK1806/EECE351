# AUBus - University Ride Sharing Platform

AUBus is a ride-sharing application designed for the AUB community. It connects student passengers with student drivers for carpooling to campus.


## Installation

### Prerequisites

**Python 3.7+** with the following packages:

```bash
pip install PyQt5 PyQtWebEngine requests
```

### Optional Dependencies
- **PyQtWebEngine**: For interactive maps (optional)
- **requests**: For weather API integration (optional)

## Running the Application

### Step 1: Start the Server

```bash
cd "EECE 351 Project /Server"
python Main.py 5050 (on mac use python3)
```

The server will start listening on `127.0.0.1:5050`.

**Expected Output:**
```
[STARTED] Server listening on 127.0.0.1:5050
```

### Step 2: Start the Client

In a new terminal:

```bash
cd "EECE 351 Project /GUI"
python login_page.py
```
Open as many terminals as you want clients.


## Configuration

### Server Configuration
Edit `backend_client.py` to change server connection:

```python
BACKEND_HOST = "127.0.0.1"  # Server IP
BACKEND_PORT = 5050         # Server port
```

### Database
The SQLite database file is created automatically as `app.db` in the Server directory.

**To reset the database:**
```bash
rm Server/app.db
```

The database will be recreated on next server start.

## Troubleshooting

### "Server not running" error
- Make sure the server is started before launching the client
- Check that port 5050 is not in use by another application
- Verify firewall settings allow local connections

### Maps not showing
- Install PyQtWebEngine: `pip install PyQtWebEngine`
- Check internet connection for map tiles

### Weather not loading
- Install requests: `pip install requests`
- Check internet connection for weather API access

### Connection issues
- Ensure both client and server use the same host/port
- Check that no firewall is blocking the connection
- Try restarting both server and client

