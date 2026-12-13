"""
HomingSim Standalone Simulator - No Docker Required
Run directly with: python sim_standalone.py
"""
import asyncio
import json
import math
import time
from datetime import datetime
from typing import Dict, List, Optional
import numpy as np
from pathlib import Path

# Simple web server
from http.server import HTTPServer, SimpleHTTPRequestHandler
import threading
import webbrowser


class Beacon:
    """Beacon emitting periodic signals"""
    def __init__(self):
        self.x, self.y, self.z = 0.0, 0.0, 0.0
        self.f_optical = 10.0
        self.f_thermal = 0.1
        self.f_acoustic = 1000.0
        self.start_time = time.time()
    
    def get_state(self):
        t = time.time() - self.start_time
        return {
            'x': self.x, 'y': self.y, 'z': self.z,
            'optical_on': (t * self.f_optical) % 1.0 < 0.5,
            'thermal_on': (t * self.f_thermal) % 1.0 < 0.5,
            'acoustic_on': True
        }


class Drone:
    """Single drone with full pipeline: sensors -> processing -> EKF -> control -> dynamics"""
    def __init__(self, drone_id: str, start_x: float, start_y: float, start_z: float, start_yaw: float):
        self.drone_id = drone_id
        # State
        self.x, self.y, self.z = start_x, start_y, start_z
        self.yaw = start_yaw  # degrees
        self.vx, self.vy, self.vz = 0.0, 0.0, 0.0
        
        # EKF state: [x, y, z, vx, vy, vz] relative to beacon
        self.ekf_x = np.array([start_x, start_y, start_z, 0.0, 0.0, 0.0])
        self.ekf_P = np.eye(6) * 1.0
        self.ekf_Q = np.diag([0.01, 0.01, 0.01, 0.1, 0.1, 0.1])
        
        # Control
        self.mode = "LONG_RANGE"
        self.last_valid_detection = time.time()
        
        # Config
        self.dt = 0.05  # 20 Hz
        self.R_th = 5.0  # near field threshold
        self.hysteresis = 1.0
        
        # Obstructions
        self.obstruction = {'optical': False, 'thermal': False, 'acoustic': False}
        
        # History for plotting
        self.history = {
            'time': [],
            'x': [], 'y': [], 'z': [],
            'est_x': [], 'est_y': [], 'est_z': [],
            'mode': [],
            'range': []
        }
    
    def sense(self, beacon: Beacon) -> Dict:
        """Simulate sensors"""
        beacon_state = beacon.get_state()
        
        # Relative position
        dx = beacon_state['x'] - self.x
        dy = beacon_state['y'] - self.y
        dz = beacon_state['z'] - self.z
        r = math.sqrt(dx**2 + dy**2 + dz**2) + 0.01
        
        # Body frame bearing
        yaw_rad = math.radians(self.yaw)
        dx_body = dx * math.cos(-yaw_rad) - dy * math.sin(-yaw_rad)
        dy_body = dx * math.sin(-yaw_rad) + dy * math.cos(-yaw_rad)
        bearing_rad = math.atan2(dy_body, dx_body)
        
        # Optical sensors
        if beacon_state['optical_on'] and not self.obstruction['optical']:
            power = 1.0 / (r**2)
            angle_left = bearing_rad - math.radians(15)
            angle_right = bearing_rad + math.radians(15)
            left_amp = power * max(0, math.cos(angle_left)) + np.random.normal(0, 0.01)
            right_amp = power * max(0, math.cos(angle_right)) + np.random.normal(0, 0.01)
            opt_sum = max(0, left_amp) + max(0, right_amp)
            opt_detected = opt_sum > 0.1
            opt_bearing = ((left_amp - right_amp) / (opt_sum + 1e-6)) * 15.0
            opt_confidence = opt_sum * 10.0 if opt_detected else 0.0
        else:
            opt_detected = False
            opt_bearing = None
            opt_confidence = 0.0
        
        # Thermal sensors
        if beacon_state['thermal_on'] and not self.obstruction['thermal']:
            power = 1.0 / (r**2)
            left_amp = power * max(0, math.cos(bearing_rad - math.radians(20))) + np.random.normal(0, 0.02)
            right_amp = power * max(0, math.cos(bearing_rad + math.radians(20))) + np.random.normal(0, 0.02)
            therm_sum = max(0, left_amp) + max(0, right_amp)
            therm_detected = therm_sum > 0.08
            therm_bearing = ((left_amp - right_amp) / (therm_sum + 1e-6)) * 20.0
            therm_confidence = therm_sum * 10.0 if therm_detected else 0.0
        else:
            therm_detected = False
            therm_bearing = None
            therm_confidence = 0.0
        
        # Acoustic (simplified)
        if beacon_state['acoustic_on'] and not self.obstruction['acoustic'] and r < 50:
            acoustic_detected = True
            acoustic_azimuth = math.degrees(bearing_rad)
            acoustic_confidence = 5.0
        else:
            acoustic_detected = False
            acoustic_azimuth = None
            acoustic_confidence = 0.0
        
        return {
            'optical': {'detected': opt_detected, 'bearing_deg': opt_bearing, 'confidence': opt_confidence},
            'thermal': {'detected': therm_detected, 'bearing_deg': therm_bearing, 'confidence': therm_confidence},
            'acoustic': {'detected': acoustic_detected, 'azimuth_deg': acoustic_azimuth, 'confidence': acoustic_confidence}
        }
    
    def ekf_predict(self):
        """EKF prediction step"""
        F = np.eye(6)
        F[0, 3] = self.dt
        F[1, 4] = self.dt
        F[2, 5] = self.dt
        self.ekf_x = F @ self.ekf_x
        self.ekf_P = F @ self.ekf_P @ F.T + self.ekf_Q
    
    def ekf_update(self, bearing_rad: float, confidence: float):
        """EKF update from bearing measurement"""
        if confidence < 1.0:
            return
        
        r_est = np.sqrt(self.ekf_x[0]**2 + self.ekf_x[1]**2 + 1e-6)
        h = np.arctan2(self.ekf_x[1], self.ekf_x[0])
        H = np.array([[- self.ekf_x[1] / (r_est**2), self.ekf_x[0] / (r_est**2), 0, 0, 0, 0]])
        R = np.array([[(5.0 / confidence) ** 2]])
        
        innovation = bearing_rad - h
        innovation = (innovation + np.pi) % (2 * np.pi) - np.pi
        S = H @ self.ekf_P @ H.T + R
        K = self.ekf_P @ H.T / S[0, 0]
        self.ekf_x += K.flatten() * innovation
        self.ekf_P = (np.eye(6) - np.outer(K, H)) @ self.ekf_P
    
    def localize(self, detections: Dict):
        """Run EKF"""
        self.ekf_predict()
        
        if detections['optical']['detected']:
            bearing_deg = detections['optical']['bearing_deg']
            confidence = detections['optical']['confidence']
            self.ekf_update(math.radians(bearing_deg), confidence)
            self.last_valid_detection = time.time()
        
        if detections['thermal']['detected']:
            bearing_deg = detections['thermal']['bearing_deg']
            confidence = detections['thermal']['confidence']
            self.ekf_update(math.radians(bearing_deg), confidence)
            self.last_valid_detection = time.time()
        
        if detections['acoustic']['detected']:
            azimuth_deg = detections['acoustic']['azimuth_deg']
            confidence = detections['acoustic']['confidence']
            if azimuth_deg is not None:
                self.ekf_update(math.radians(azimuth_deg), confidence)
                self.last_valid_detection = time.time()
    
    def navigate(self) -> Dict:
        """State machine + PID control"""
        est_x, est_y, est_z = self.ekf_x[0], self.ekf_x[1], self.ekf_x[2]
        est_vx, est_vy, est_vz = self.ekf_x[3], self.ekf_x[4], self.ekf_x[5]
        
        r = math.sqrt(est_x**2 + est_y**2 + est_z**2)
        vel_mag = math.sqrt(est_vx**2 + est_vy**2 + est_vz**2)
        heading_error = math.atan2(est_y, est_x)
        
        # State transitions
        time_since_valid = time.time() - self.last_valid_detection
        if time_since_valid > 5.0:
            self.mode = "SEARCH"
        elif r < 0.5 and vel_mag < 0.1:
            self.mode = "ALIGNED_HOLD"
        elif r < self.R_th:
            if self.mode != "ALIGNED_HOLD":
                self.mode = "NEAR_FIELD"
        elif r > self.R_th + self.hysteresis and self.mode == "NEAR_FIELD":
            self.mode = "LONG_RANGE"
        elif self.mode == "SEARCH" and time_since_valid < 1.0:
            self.mode = "LONG_RANGE"
        
        # Control
        if self.mode == "SEARCH":
            cmd_vx, cmd_vy, cmd_vz = 0.0, 0.0, 0.0
            cmd_yaw_rate = 10.0
        elif self.mode == "ALIGNED_HOLD":
            cmd_vx, cmd_vy, cmd_vz = 0.0, 0.0, 0.0
            cmd_yaw_rate = 0.0
        else:
            cmd_yaw_rate = np.clip(0.5 * math.degrees(heading_error), -30, 30)
            desired_vel = 0.3 * r
            speed_scale = min(1.0, r / 2.0)
            cmd_vel = np.clip(desired_vel * speed_scale, 0.2 if r > 0.5 else 0.0, 2.0)
            cmd_vx = cmd_vel
            cmd_vy = 0.0
            cmd_vz = -0.1 * est_z
        
        return {'vx': cmd_vx, 'vy': cmd_vy, 'vz': cmd_vz, 'yaw_rate': cmd_yaw_rate}
    
    def integrate_dynamics(self, cmd: Dict):
        """Update drone position"""
        # Clamp commands
        vx = np.clip(cmd['vx'], -2.5, 2.5)
        vy = np.clip(cmd['vy'], -2.5, 2.5)
        vz = np.clip(cmd['vz'], -2.5, 2.5)
        yaw_rate = np.clip(cmd['yaw_rate'], -40, 40)
        
        # Body to world frame
        yaw_rad = math.radians(self.yaw)
        vx_world = vx * math.cos(yaw_rad) - vy * math.sin(yaw_rad)
        vy_world = vx * math.sin(yaw_rad) + vy * math.cos(yaw_rad)
        vz_world = vz
        
        # Integrate
        self.x += vx_world * self.dt
        self.y += vy_world * self.dt
        self.z += vz_world * self.dt
        self.z = max(0.0, self.z)
        self.yaw += yaw_rate * self.dt
        self.yaw = (self.yaw + 180) % 360 - 180
        
        self.vx, self.vy, self.vz = vx, vy, vz
    
    def step(self, beacon: Beacon):
        """Single simulation step"""
        detections = self.sense(beacon)
        self.localize(detections)
        cmd = self.navigate()
        self.integrate_dynamics(cmd)
        
        # Record history
        r = math.sqrt(self.x**2 + self.y**2 + self.z**2)
        self.history['time'].append(time.time())
        self.history['x'].append(self.x)
        self.history['y'].append(self.y)
        self.history['z'].append(self.z)
        self.history['est_x'].append(self.ekf_x[0])
        self.history['est_y'].append(self.ekf_x[1])
        self.history['est_z'].append(self.ekf_x[2])
        self.history['mode'].append(self.mode)
        self.history['range'].append(r)
    
    def get_status(self):
        """Get current status for UI"""
        r = math.sqrt(self.x**2 + self.y**2 + self.z**2)
        est_r = math.sqrt(self.ekf_x[0]**2 + self.ekf_x[1]**2 + self.ekf_x[2]**2)
        return {
            'drone_id': self.drone_id,
            'x': self.x, 'y': self.y, 'z': self.z,
            'yaw': self.yaw,
            'est_x': self.ekf_x[0], 'est_y': self.ekf_x[1], 'est_z': self.ekf_x[2],
            'mode': self.mode,
            'range': r,
            'est_range': est_r,
            'obstruction': self.obstruction
        }


class Simulation:
    """Main simulation controller"""
    def __init__(self):
        self.beacon = Beacon()
        self.drones: List[Drone] = []
        self.running = False
        self.paused = False
        self.start_time = None
    
    def load_scenario(self, scenario_file: str):
        """Load scenario from JSON"""
        with open(scenario_file) as f:
            config = json.load(f)
        
        self.drones.clear()
        for pose in config['start_poses']:
            drone = Drone(
                pose['drone_id'],
                pose['x'], pose['y'], pose['z'],
                pose.get('yaw_deg', 180.0)
            )
            # Set obstructions
            if pose['drone_id'] in config.get('obstruction', {}):
                drone.obstruction.update(config['obstruction'][pose['drone_id']])
            self.drones.append(drone)
    
    def start(self):
        """Start simulation"""
        self.running = True
        self.paused = False
        self.start_time = time.time()
        print(f"Simulation started with {len(self.drones)} drone(s)")
    
    def pause(self):
        """Pause simulation"""
        self.paused = not self.paused
    
    def stop(self):
        """Stop simulation"""
        self.running = False
        print("Simulation stopped")
    
    def step(self):
        """Single simulation step for all drones"""
        if not self.running or self.paused:
            return
        
        for drone in self.drones:
            drone.step(self.beacon)
    
    def get_state(self):
        """Get full simulation state for UI"""
        return {
            'running': self.running,
            'paused': self.paused,
            'elapsed': time.time() - self.start_time if self.start_time else 0,
            'beacon': self.beacon.get_state(),
            'drones': [d.get_status() for d in self.drones]
        }


# Global simulation instance
sim = Simulation()


def run_simulation_loop():
    """Background thread running simulation"""
    while True:
        sim.step()
        time.sleep(0.05)  # 20 Hz


if __name__ == "__main__":
    print("=" * 60)
    print("HomingSim Standalone Simulator")
    print("=" * 60)
    print()
    
    # Load default scenario
    sim.load_scenario("scenarios/s1_clear.json")
    
    # Start simulation thread
    sim_thread = threading.Thread(target=run_simulation_loop, daemon=True)
    sim_thread.start()
    
    # Start simulation
    sim.start()
    
    print("Simulation running...")
    print("Opening dashboard in browser...")
    print()
    print("Dashboard will be at: http://localhost:8080")
    print("Press Ctrl+C to stop")
    print()
    
    # Create web UI files
    Path("web_ui").mkdir(exist_ok=True)
    
    # We'll create the UI next
    print("UI will be created in next step...")
    print("For now, running headless simulation for 60 seconds...")
    
    try:
        time.sleep(60)
        sim.stop()
        
        # Print results
        if sim.drones:
            drone = sim.drones[0]
            final_range = math.sqrt(drone.x**2 + drone.y**2 + drone.z**2)
            print(f"\nResults:")
            print(f"  Final range: {final_range:.2f} m")
            print(f"  Final mode: {drone.mode}")
            print(f"  Position: ({drone.x:.2f}, {drone.y:.2f}, {drone.z:.2f})")
            print(f"  Success: {'YES' if drone.mode == 'ALIGNED_HOLD' else 'NO'}")
    
    except KeyboardInterrupt:
        print("\nStopping simulation...")
        sim.stop()
