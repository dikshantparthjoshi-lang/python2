import sys
import numpy as np
import scipy.constants as const
import matplotlib.pyplot as plt
import thermo as t
import api
import calc
from matplotlib.widgets import *

R_bar = const.R * (const.kilo / const.bar)

def bar(pa_value):
    """Convert Pressure from Pascals to Bar."""
    k = calc.power(10, -5)
    return float(f"{(pa_value * k):.5f}")

def cal_a(Tc, Pc_bar):
    """Calculate Van der Waals attraction constant 'a' (Tc MUST be squared)."""
    return (27 * (R_bar**2) * (Tc**2)) / (64 * Pc_bar)

def cal_b(Tc, Pc_bar):
    """Calculate Van der Waals repulsion/volume constant 'b'."""
    return (R_bar * Tc) / (8 * Pc_bar)

def v_critical(b):
    """Calculate Critical Molar Volume (Vc = 3b)."""
    return 3 * b

def vanderwall_volume(T, Pc_bar, a, b):
    """Solve the cubic Van der Waals equation for molar volume roots."""
    #Cubic form: V^3 - (b + RT/P)V^2 + (a/P)V - ab/P = 0
    A = 1.0
    B = -(b + (R_bar * T) / Pc_bar)
    C = a / Pc_bar
    D = -(a * b) / Pc_bar

    coeffs = [A, B, C, D]
    roots = np.roots(coeffs)
    
    #Filter out imaginary roots and keep only real numbers
    real_roots = roots[np.isclose(roots.imag, 0,atol= 1e-100)].real
    return sorted(real_roots.tolist())# sort the roots in ascending order for clarity

def generate_volume_dict(b):
    """Generate 1,000 volume points scaled dynamically to the molecule size 'b'."""
    V = np.linspace(b * 1.05, b * 8.0, 1000).tolist()
    return {"Volume": V}

def plot_all_isotherms(sy, Tc, Pc_bar, user_T, a, b):
    """Calculate pressures and plot isotherms on a dynamically zoomed axis."""
    T_below = Tc * 0.85  #Below Tc: Shows the phase-change wiggle
    T_crit = Tc          #At Tc: Shows the critical inflection point
    T_above = Tc * 1.15  #Above Tc: Shows smooth supercritical curve

    vol_list = generate_volume_dict(b)["Volume"]
    
    k = {"P_below": [],"P_crit": [],"P_above": [],"P_user": []}

    for v in vol_list:
        k["P_below"].append((R_bar * T_below) / (v - b) - (a / (v**2)))
        k["P_crit"].append((R_bar * T_crit) / (v - b) - (a / (v**2)))
        k["P_above"].append((R_bar * T_above) / (v - b) - (a / (v**2)))
        k["P_user"].append((R_bar * user_T) / (v - b) - (a / (v**2)))

    #Create a single figure and leave room at the bottom for the slider
    fig,ax = plt.subplots(figsize=(10, 6))
    fig.subplots_adjust(bottom=0.2)

    #Plot the 3 reference isotherms + the interactive user isotherm
    ax.plot(vol_list, k["P_below"], label=f'Below Tc ({T_below:.1f} K) - Wiggle', color='blue', linewidth=2)
    ax.plot(vol_list, k["P_crit"], label=f'At Tc ({T_crit:.1f} K) - Critical', color='green', linewidth=2)
    ax.plot(vol_list, k["P_above"], label=f'Above Tc ({T_above:.1f} K) - Smooth', color='red', linewidth=2)
    l, = ax.plot(vol_list, k["P_user"], label=f'Your Temp ({user_T:.1f} K)', color='purple', linestyle=':')

    #Plot the exact Critical Point dot at (Vc, Pc)
    Vc = v_critical(b)
    ax.scatter([Vc], [Pc_bar], color='black', zorder=5, s=60, label=f'Critical Point (Vc={Vc:.3f} L/mol)')
    ax.axhline(Pc_bar, color='gray', linestyle='--', alpha=0.7, label=f'Pc ({Pc_bar} Bar)')

    #Slider and Reset button
    slider = Slider(ax=fig.add_axes([0.25, 0.05, 0.50, 0.03]),label='Temperature (K)',valmin=Tc * 0.5,valmax=Tc * 2.0,valinit=user_T)

    def update(val):
        T_new = slider.val
        k["P_user"] = [(R_bar * T_new) / (v - b) - (a / (v**2)) for v in vol_list]
        l.set_ydata(k["P_user"])
        l.set_label(f'Your Temp ({T_new:.1f} K)')
        ax.legend()
        fig.canvas.draw_idle()

    slider.on_changed(update)

    reset_ax = fig.add_axes([0.81, 0.05, 0.1, 0.03])
    reset_button = Button(reset_ax, 'Reset', color='lightgray', hovercolor='0.975')

    def reset(event):
        slider.reset()

    reset_button.on_clicked(reset)

    #Formatting and Dynamic Camera Zoom
    ax.set_title(f"Van der Waals Isotherms for {sy}")
    ax.set_xlabel("Molar Volume (L/mol)")
    ax.set_ylabel("Pressure (Bar)")

    ax.set_xlim(b, b * 6.0)
    ax.set_ylim(0, 20.0 * Pc_bar)

    ax.legend()
    ax.grid(True)
    plt.show()

while True:
    try:
        T = float(input("Enter the temperature (in Kelvin): "))
        if T <= 0:
            print("Error: Temperature must be a positive number greater than 0.")
            continue #continue the loop to ask for input again
        break #exit the loop if input is valid
    except ValueError:
        print("Invalid input. Please enter a numerical value.")

db = api.fetch_all_elements()
if db is None:
    print("You are not connected to the internet. Calculator can't be used.")
    sys.exit() #Immediately exit the program if no internet connection is detected.

while True:
    element = input("Please enter the chemical symbol: ").lower().strip()
    while element not in api.symbol_element(element):
        print("Please provide a valid symbol.")
        element = input("Please enter the chemical symbol: ").lower().strip()

    sy = api.get_element_data(element)["name"]
    gas = t.Chemical(sy)

    #Safety check for elements with missing database values
    if gas.Tc is None or gas.Pc is None:
        print(f"Error: Critical data for {sy} is missing from the database.")
        print("Please try another element (e.g., Kr, Xe, O, N, K).")
        continue

    Tc = gas.Tc
    Pc_bar = bar(gas.Pc)
    a = cal_a(Tc, Pc_bar)
    b = cal_b(Tc, Pc_bar)

    print(f"--- {sy} Properties ---")
    print(f"Critical Temperature (Tc): {Tc} K")
    print(f"Critical Pressure (Pc): {Pc_bar} Bar")
    print(f"Critical Volume (Vc): {v_critical(b):.5f} L/mol")
    print(f"VdW Constant 'a': {a:.5f} | Constant 'b': {b:.5f}")

    #Solve and print cubic roots for the user's Temperature
    v_roots = vanderwall_volume(T, Pc_bar, a, b)
    if len(v_roots) == 1:
        print(f"At {T} K (Above Tc), there is 1 real root: {v_roots[0]:.5f} L/mol")
    elif len(v_roots) == 3:
        print(f"At {T} K (Below Tc), there are 3 real roots:")
        print(f"  -> Liquid Volume (V_min): {v_roots[0]:.5f} L/mol")
        print(f"  -> Unstable Middle Root:  {v_roots[1]:.5f} L/mol")
        print(f"  -> Vapor Volume (V_max):  {v_roots[2]:.5f} L/mol")

    # Draw the graph
    plot_all_isotherms(sy, Tc, Pc_bar, T, a, b)
    break