import os

import matplotlib.pyplot as plt
import numpy as np

from app.core.config import settings
from app.services.fuzzy_engine import triangular_membership


def generate_membership_plots(output_path: str):
    """
    Plots the triangular membership functions for all four sensor inputs and saves the plot to disk.
    """
    # Create subplots
    fig, axs = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle("Fuzzy Risk Engine - Sensor Membership Curves", fontsize=16, fontweight='bold', color='#102015')

    # Define plot configurations
    plots_config = [
        {
            "ax": axs[0, 0],
            "title": "Temperature (°C)",
            "x_range": np.linspace(0, 60, 500),
            "memberships": [
                ("Low", settings.FUZZY_TEMP_LOW, "blue"),
                ("Medium", settings.FUZZY_TEMP_MEDIUM, "green"),
                ("High", settings.FUZZY_TEMP_HIGH, "orange"),
                ("Extreme", settings.FUZZY_TEMP_EXTREME, "red")
            ]
        },
        {
            "ax": axs[0, 1],
            "title": "Relative Humidity (%)",
            "x_range": np.linspace(0, 100, 500),
            "memberships": [
                ("Extreme (Very Dry)", settings.FUZZY_HUM_EXTREME, "red"),
                ("High (Dry)", settings.FUZZY_HUM_HIGH, "orange"),
                ("Medium (Normal)", settings.FUZZY_HUM_MEDIUM, "green"),
                ("Low (Humid)", settings.FUZZY_HUM_LOW, "blue")
            ]
        },
        {
            "ax": axs[1, 0],
            "title": "Smoke Density (ppm)",
            "x_range": np.linspace(0, 400, 500),
            "memberships": [
                ("Low", settings.FUZZY_SMOKE_LOW, "blue"),
                ("Medium", settings.FUZZY_SMOKE_MEDIUM, "green"),
                ("High", settings.FUZZY_SMOKE_HIGH, "orange"),
                ("Extreme", settings.FUZZY_SMOKE_EXTREME, "red")
            ]
        },
        {
            "ax": axs[1, 1],
            "title": "Wind Speed (km/h)",
            "x_range": np.linspace(0, 100, 500),
            "memberships": [
                ("Low", settings.FUZZY_WIND_LOW, "blue"),
                ("Medium", settings.FUZZY_WIND_MEDIUM, "green"),
                ("High", settings.FUZZY_WIND_HIGH, "orange"),
                ("Extreme", settings.FUZZY_WIND_EXTREME, "red")
            ]
        }
    ]

    # Plot membership curves
    for cfg in plots_config:
        ax = cfg["ax"]
        ax.set_title(cfg["title"], fontsize=12, fontweight='bold', pad=10)
        ax.set_ylim(-0.05, 1.05)
        ax.set_ylabel("Membership Degree (μ)", fontsize=10)
        ax.grid(True, linestyle="--", alpha=0.5)

        for name, bounds, color in cfg["memberships"]:
            y = [triangular_membership(val, *bounds) for val in cfg["x_range"]]
            ax.plot(cfg["x_range"], y, label=name, color=color, linewidth=2)

        ax.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="lightgray")

    plt.tight_layout(rect=[0, 0, 1, 0.95])

    # Save figure
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Membership functions visualization saved to {output_path}")

if __name__ == "__main__":
    # If run as script, save it to the current app/services folder
    current_dir = os.path.dirname(os.path.abspath(__file__))
    generate_membership_plots(os.path.join(current_dir, "fuzzy_membership.png"))
