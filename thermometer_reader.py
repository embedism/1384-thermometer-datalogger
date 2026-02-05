import serial
import time
import struct
import argparse
import threading

# Global state to keep track of the latest readings for each channel
latest_readings = {
    1: {"f": None, "c": None},
    2: {"f": None, "c": None},
    3: {"f": None, "c": None},
    4: {"f": None, "c": None}
}

# Persistence Filter State
# We need 6 N/A readings in a row before we actually output N/A.
# In the meantime, we "interpolate" by holding the last known good value.
consecutive_na = {1: 0, 2: 0, 3: 0, 4: 0}
last_valid_f = {1: None, 2: None, 3: None, 4: None}
last_valid_c = {1: None, 2: None, 3: None, 4: None}

# Event to allow clean exit from external threads (like GUI)
stop_event = threading.Event()

def parse_packet(data):
    """
    Parses a 12-byte packet and updates the global state with persistence filtering.
    """
    if len(data) == 12 and data[0] == 0x02 and data[11] == 0x03:
        status = data[1]
        # Map lower 2 bits to channel 1-4
        channel = (status & 0x03) + 1
        
        # Slot 3 (index 6-7) is the 'Connected' flag
        probe_connected = struct.unpack('>h', data[6:8])[0] > 10
        
        # Slot 2 (index 4-5) is the temperature
        val = struct.unpack('>h', data[4:6])[0]
        
        current_f = None
        current_c = None

        if probe_connected and val != 32767:
            current_f = float(val)
            current_c = (current_f - 32) * 5 / 9
            
            # Valid reading: Reset counter and update 'last valid'
            consecutive_na[channel] = 0
            last_valid_f[channel] = current_f
            last_valid_c[channel] = current_c
            
            # Update global state immediately
            latest_readings[channel]["f"] = current_f
            latest_readings[channel]["c"] = current_c
        else:
            # N/A reading: Increment counter
            consecutive_na[channel] += 1
            
            if consecutive_na[channel] >= 6:
                # 6 in a row: Officially N/A
                latest_readings[channel]["f"] = None
                latest_readings[channel]["c"] = None
                last_valid_f[channel] = None
                last_valid_c[channel] = None
            else:
                # Less than 6: Interpolate (hold last valid)
                latest_readings[channel]["f"] = last_valid_f[channel]
                latest_readings[channel]["c"] = last_valid_c[channel]
                
        return True
    return False

def get_packet(ser):
    """Synchronizes and reads a 12-byte packet."""
    start_time = time.time()
    while time.time() - start_time < 2.0:
        byte = ser.read(1)
        if byte == b'\x02':
            remainder = ser.read(11)
            if len(remainder) == 11 and remainder[10] == 0x03:
                return byte + remainder
    return None

def read_thermometer(port='COM15', baudrate=19200, debug=False, count=None):
    """
    Reads data from the RS Pro 1384 Digital Thermometer.
    """
    readings_done = 0
    ser = None
    stop_event.clear()

    try:
        ser = serial.Serial(
            port=port,
            baudrate=baudrate,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=0.2
        )
        
        # 'Prime and Wake' Sequence
        # High voltage to wake optical isolator
        ser.dtr = True
        ser.rts = True
        time.sleep(1.5)
        
        # Set to operating state (DTR Low, RTS High)
        ser.dtr = False
        ser.rts = True
        time.sleep(1.5)
        
        # 3. Clear any startup garbage
        ser.reset_input_buffer()
        ser.reset_output_buffer()
        
        print(f"Connected to {port} (Interface Primed). Press Ctrl+C to stop.")

        while not stop_event.is_set():
            if count is not None and readings_done >= count:
                break

            ser.write(bytes([0x01]))
            data = get_packet(ser)
            
            if debug and data:
                print(f"Raw hex: {data.hex().upper()}")

            if data:
                if parse_packet(data):
                    out = f"[{port}] "
                    for i in range(1, 5):
                        f = latest_readings[i]["f"]
                        c = latest_readings[i]["c"]
                        if f is not None:
                            out += f"T{i}: {f:.1f}°F ({c:.1f}°C) | "
                        else:
                            out += f"T{i}: N/A | "
                    print(out.rstrip(" | "))
                    readings_done += 1
            
            time.sleep(0.5)

    except serial.SerialException as e:
        print(f"Error: Could not open serial port {port}: {e}")
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        if ser and ser.is_open:
            # Set lines low before closing
            ser.dtr = False
            ser.rts = False
            ser.close()
            print("Port closed safely.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Read RS Pro 1384 Digital Thermometer')
    parser.add_argument('--port', default='COM15', help='Serial port (default: COM15)')
    parser.add_argument('--baud', type=int, default=19200, help='Baud rate (default: 19200)')
    parser.add_argument('--debug', action='store_true', help='Show raw hex data')
    parser.add_argument('--count', type=int, help='Number of readings to take before exiting')
    
    args = parser.parse_args()
    read_thermometer(port=args.port, baudrate=args.baud, debug=args.debug, count=args.count)
