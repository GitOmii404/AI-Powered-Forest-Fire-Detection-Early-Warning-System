import math
import os

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter


def generate_propagation_gif(output_path: str):
    """
    Simulates and generates an animated GIF showing fire propagation across a WSN grid.
    """
    # 1. Setup 15 nodes in a 5x3 grid layout
    nodes = []
    node_id_counter = 1
    for r in range(3):
        y = 20 + r * 30
        for c in range(5):
            x = 15 + c * 35
            nodes.append({
                "id": f"node_{node_id_counter}",
                "x": float(x),
                "y": float(y),
                "temperature": 35.0 if node_id_counter == 8 else 24.0, # Center ignition node starts hot
                "humidity": 12.0 if node_id_counter == 8 else 45.0,    # Center ignition node starts dry
                "status": "FIRE" if node_id_counter == 8 else "SAFE",
                "accumulated_ignition": 100.0 if node_id_counter == 8 else 0.0
            })
            node_id_counter += 1

    # Environmental wind vector parameters
    wind_speed = 22.0 # km/h
    wind_direction_str = "NE" # blowing toward Northeast (45 degrees)
    wind_directions_map = {
        "N": 90.0, "NE": 45.0, "E": 0.0, "SE": 315.0,
        "S": 270.0, "SW": 225.0, "W": 180.0, "NW": 135.0
    }
    wind_angle = wind_directions_map[wind_direction_str]

    # Compile simulation sequence
    history = []
    # Frame 0
    history.append([node.copy() for node in nodes])

    # Run 18 propagation cycles
    for step in range(18):
        current_states = [node.copy() for node in history[-1]]
        burning_nodes = [n for n in current_states if n["status"] == "FIRE"]

        for target in current_states:
            if target["status"] == "FIRE":
                continue

            for source in burning_nodes:
                # Compute distance
                dx = target["x"] - source["x"]
                dy = target["y"] - source["y"]
                distance = math.sqrt(dx*dx + dy*dy)

                # Check within spread radius (45 units)
                if distance <= 45.0 and distance > 0.0:
                    # Directional angle
                    theta_ab = math.degrees(math.atan2(dy, dx))

                    # Wind alignment multiplier (cosine delta)
                    delta_angle = math.radians(wind_angle - theta_ab)
                    cos_align = math.cos(delta_angle)
                    wind_factor = 1.0 + 0.05 * wind_speed * max(-0.5, cos_align)

                    # Target telemetry factors
                    temp_factor = max(0.1, min(3.0, target["temperature"] / 25.0))
                    hum_factor = max(0.1, min(3.0, (100.0 - target["humidity"]) / 50.0))

                    # Distance factor (inverse square)
                    dist_factor = min(1.0, 25.0 / (distance ** 2))

                    # Compute rate contribution
                    rate = 14.0 * wind_factor * temp_factor * hum_factor * dist_factor
                    target["accumulated_ignition"] += rate

                    # Transition to warning as fire approaches
                    if target["accumulated_ignition"] > 25.0 and target["status"] == "SAFE":
                        target["status"] = "WARNING"
                        target["temperature"] += 3.5
                        target["humidity"] = max(5.0, target["humidity"] - 8.0)

                    if target["accumulated_ignition"] >= 100.0:
                        target["status"] = "FIRE"
                        target["accumulated_ignition"] = 100.0
                        break # Node ignited

        history.append(current_states)

    # Render GIF using Matplotlib
    fig, ax = plt.subplots(figsize=(11, 7))

    def update(frame_idx):
        ax.clear()
        ax.set_title(f"Forest Wildfire Propagation Simulation - Step {frame_idx}", fontsize=14, fontweight='bold', pad=15)
        ax.set_xlim(0, 180)
        ax.set_ylim(0, 120)
        ax.set_xlabel("X Coordinate (meters)", fontsize=10)
        ax.set_ylabel("Y Coordinate (meters)", fontsize=10)
        ax.grid(True, linestyle="--", alpha=0.3)

        # Plot wind direction arrow
        arrow_dx = 10 * math.cos(math.radians(wind_angle))
        arrow_dy = 10 * math.sin(math.radians(wind_angle))
        ax.annotate(f"Wind: {wind_direction_str} ({wind_speed} km/h)", xy=(160, 110), xytext=(135, 110),
                    arrowprops=dict(facecolor='red', shrink=0.05, width=2, headwidth=6))

        frame_nodes = history[frame_idx]

        # Draw fire spread lines between burning nodes
        burning_coords = [(n["x"], n["y"]) for n in frame_nodes if n["status"] == "FIRE"]
        for i in range(len(burning_coords)):
            for j in range(i+1, len(burning_coords)):
                x_vals = [burning_coords[i][0], burning_coords[j][0]]
                y_vals = [burning_coords[i][1], burning_coords[j][1]]
                dist = math.sqrt((x_vals[0] - x_vals[1])**2 + (y_vals[0] - y_vals[1])**2)
                if dist <= 45.0:
                    ax.plot(x_vals, y_vals, color="red", linestyle="--", alpha=0.4, linewidth=2)

        # Draw nodes
        for node in frame_nodes:
            status = node["status"]
            if status == "FIRE":
                color = "red"
                size = 350
                label_color = "white"
            elif status == "WARNING":
                color = "orange"
                size = 250
                label_color = "black"
            else:
                color = "green"
                size = 185
                label_color = "black"

            ax.scatter(node["x"], node["y"], s=size, color=color, edgecolors="black", zorder=3)
            ax.text(node["x"], node["y"], node["id"].replace("node_", ""), color=label_color,
                    ha="center", va="center", fontweight="bold", zorder=4)

            # Show temperature above node
            ax.text(node["x"], node["y"] + 6, f"{node['temperature']:.0f}°C", fontsize=8, ha="center")

    anim = FuncAnimation(fig, update, frames=len(history), interval=400)

    # Save as GIF
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    writer = PillowWriter(fps=2)
    anim.save(output_path, writer=writer)
    plt.close()
    print(f"Fire propagation animation saved to {output_path}")

if __name__ == "__main__":
    current_dir = os.path.dirname(os.path.abspath(__file__))
    generate_propagation_gif(os.path.join(current_dir, "fire_propagation.gif"))
