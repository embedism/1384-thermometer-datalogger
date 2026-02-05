# RS Pro 1384 Thermometer Data Logger

A Python-based interface and graphical dashboard for the **RS Pro 1384 Digital Thermometer** (and compatible models like the Center 309). This project allows for real-time temperature monitoring, graphing, and data logging to CSV via a PC interface cable.

## Features

* **Modern GUI Dashboard:** A custom `tkinter` interface with a dark mode theme.
* **Live Graphing:** Real-time plotting of up to 4 temperature channels using `matplotlib`.
* **Data Recording:** Log temperature data (Timestamp, T1-T4) directly to CSV files.
* **Signal Filtering:** Includes a persistence filter to smooth out "N/A" reading glitches common with the optical serial interface.
* **Headless Mode:** Can be run as a standalone command-line script for background logging.
* **Auto-Wake:** Implements the specific DTR/RTS "Prime and Wake" sequence required to activate the thermometer's optical isolator.

## Files

* `thermometer_gui.py`: The main application entry point. Launches the graphical user interface.
* `thermometer_reader.py`: The backend driver. Handles serial communication, packet parsing, and data smoothing. Can be run standalone.
* `test_thermometer.py`: Unit tests to verify packet parsing logic.

## Requirements

### Hardware

* RS Pro 1384 Digital Thermometer (4-Channel) or compatible.
* PC Interface Cable.

### Software

* Python 3.7+
* Required Python packages:

```bash
pip install pyserial matplotlib numpy

```

*(Note: The standard `tkinter` library is usually included with Python, but Linux users may need to install `python3-tk`)*.

## Usage

### 1. Graphical Interface (GUI)

This is the primary way to use the tool.

1. Connect the thermometer to your computer via USB.
2. Run the GUI script:
```bash
python thermometer_gui.py

```


3. **Dashboard Controls:**
* **COM Port:** Enter your device's port (e.g., `COM3` on Windows, `/dev/ttyUSB0` on Linux).
* **Connect:** Starts the serial thread. You should see live readings immediately.
* **Start Rec:** Prompts to save a `.csv` file and begins logging data.



### 2. Command Line Interface (CLI)

Useful for headless logging or debugging connection issues without loading the GUI.

```bash
python thermometer_reader.py --port COM15 --baud 19200 --debug

```

**Arguments:**

* `--port`: The serial port to connect to (Default: `COM15`).
* `--baud`: Baud rate (Default: `19200`).
* `--debug`: Prints raw hex packets to the console.
* `--count`: Number of readings to take before exiting (optional).

### 3. Running Tests

To verify that the packet parsing logic is working correctly:

```bash
python test_thermometer.py

```

## Technical Details

### Protocol & Connection

The RS Pro 1384 uses a specific initiation sequence to wake up the optical interface. The `thermometer_reader.py` script handles this automatically:

1. **DTR High / RTS High** (1.5s): Wakes the optical isolator.
2. **DTR Low / RTS High** (1.5s): Sets the interface to the operating state.

### Packet Structure

The device communicates via 12-byte packets triggered by sending `0x01` to the device.

* **Byte 0:** Start of Text (`0x02`)
* **Byte 1:** Status (contains Channel ID)
* **Bytes 4-5:** Temperature Value (Raw integer)
* **Bytes 6-7:** Probe Connection Status
* **Byte 11:** End of Text (`0x03`)

### Persistence Filtering

The optical connection can occasionally drop a frame or report a disconnection briefly. The reader implements a "Persistence Filter" that requires **6 consecutive N/A readings** before officially reporting a channel as disconnected. During brief dropouts, it holds the last known valid temperature to prevent gaps in the graph.

## License

This project is open-source. See the `LICENSE.md` file or the "About" tab in the GUI for specific licensing details.

**Credit:** Developed by [Embedism](https://embedism.com).