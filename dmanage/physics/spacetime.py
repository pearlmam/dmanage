# -*- coding: utf-8 -*-

import numpy as np

PI = np.pi
TWOPI = 2.0 * np.pi
BUFF_MASK = 2


# Helper for VSim's Heaviside step function H(x)
def h(x):
    return np.heaviside(x, 1.0)


# Helpers for VSim's geometry masks used in ring()
def geo_circle(x, y, radius):
    return h(radius**2 - x**2 - y**2)


def geo_hole(x, y, radius):
    return h(x**2 + y**2 - radius**2)


# **************************************************
#        time functions
# **************************************************

# --------------------------------------
#          Step functions
# --------------------------------------
def sine_step(t, riseTime):
    return np.sin((0.5 * PI) * np.maximum(0.0, np.minimum(1.0, t / riseTime))) ** 2


def exp_step(t, riseTime):
    return 1.0 - np.exp(-1.0 * np.maximum(0.0, t) / (riseTime / 4.0))


def smooth_step(t, riseTime):
    x = np.clip(t / riseTime, 0.0, 1.0)
    return 3.0 * x**2 - 2.0 * x**3


def sigmoid_step(t, riseTime):
    return 1.0 / (1.0 + np.exp((-12.0 / riseTime) * (t - riseTime / 2.0)))


def ramp_step(t, riseTime):
    return np.maximum(np.minimum(t / riseTime, 1.0), 0.0)


# --------------------------------------
#          Decay functions
# --------------------------------------
def simple_decay(t, tau):
    return 1.0 - np.maximum(t, 0.0) / (np.maximum(t, 0.0) + tau)


# --------------------------------------
#    Pulse Functions
# --------------------------------------
def sine_pulse(t, P):
    return np.sin(PI * np.maximum(0.0, np.minimum(1.0, t / P))) ** 2


def freq_band(t, freq_lo, freq_hi, del_f, t_off):
    dt = t - 0.5 * t_off
    return (
        (np.sin(TWOPI * freq_hi * dt) - np.sin(TWOPI * freq_lo * dt))
        / ((TWOPI * freq_hi - TWOPI * freq_lo) * dt)
        * np.exp(-(del_f**2) * dt**2)
        * h(t_off - t)
    )


# --------------------------------------
#       periodic functions
# --------------------------------------
def sine_signal(t, freq):
    return np.sin((TWOPI * freq) * t)


# see https://en.wikipedia.org/wiki/Chirp
# frequency sweep from f0 to f1 in T seconds
def linear_chirp(t, f0, f1, T):
    return np.sin(TWOPI * (((f1 - f0) / 2.0 / T) * t**2 + f0 * t))


# see https://en.wikipedia.org/wiki/Chirp, normalized T=1 so that (f1/f0)^(1/T) doesn't blow up
def exp_chirp(t, f0, f1, T):
    return np.sin((TWOPI * f0 * T / np.log(f1 / f0)) * ((f1 / f0) ** (t / T) - 1.0))


def square_wave(t, freq, duty):
    # np.ceil(np.maximum(0.5 * (sine_signal(t, freq) - np.sin(PI * duty + PI / 2)), 0)) - 0.5
    return 2.0 * np.ceil(0.5 * (np.cos(TWOPI * freq * t) - np.sin(PI * duty + PI / 2.0))) - 1.0


# riseTime is defined as the fraction of the period
def ramp_step_square_wave(t, freq, duty, riseTime):
    return (
        2.0 * ramp_step(mod_t(t, 1.0 / freq), riseTime / freq)
        - 2.0 * ramp_step(mod_t(t, 1.0 / freq) - duty / freq, riseTime / freq)
        - 1.0
    )


def _sine_step_square_wave(t, freq, duty, riseTime):
    return (
        2.0 * sine_step(mod_t(t, 1.0 / freq) - riseTime / freq / 2.0, riseTime / freq)
        - 2.0
        * sine_step(
            mod_t(t, 1.0 / freq) - duty / freq + riseTime / freq / 2.0, riseTime / freq
        )
        - 1.0
    )


# this function centers the peak about zero rather than starting high at 0
def sine_step_square_wave(t, freq, duty, riseTime):
    return _sine_step_square_wave(t + 1.0 / freq / 4.0, freq, duty, riseTime)


def sine_pulse_train(t, freq, duty):
    return sine_pulse(mod_t(t, 1.0 / freq), (1.0 / freq) * duty)


# **************************************************
#        Spatial functions
# **************************************************

# non-divergent form for the x and y comps of an electric field in a coax
def r_hat_over_r_component(x1, x2, DX1, DX2):
    return (
        np.arctan2(x1, x2 - 0.5 * DX2) - np.arctan2(x1, x2 + 0.5 * DX2)
    ) / DX2


# mask for the coax, extending a little bit inside the center rod and outside the outer sleeve
def coax_input_mask(A, B, DA, DB, innerRadius, outerRadius):
    buf = np.sqrt((BUFF_MASK * DA) ** 2 + (BUFF_MASK * DB) ** 2)
    return h((outerRadius + buf) ** 2 - A**2 - B**2) * h(
        A**2 + B**2 - np.maximum(0.0, innerRadius - buf) ** 2
    )


# mask for the coax, extending a little bit outside the center rod and outside the outer sleeve
# def coax_input_mask(A, B, DA, DB, innerRadius, outerRadius):
#     buf = np.sqrt((0.1 * DA) ** 2 + (0.1 * DB) ** 2)
#     return h((outerRadius - buf) ** 2 - A**2 - B**2) * h(
#         A**2 + B**2 - (innerRadius + buf) ** 2
#     )


# wedge function where A1<A2
def wedge(x, y, A1, A2):
    return h(angle_2pi(A2) - atan_2pi(y, x)) * h(atan_2pi(y, x) - angle_2pi(A1))


# inverse wedge function where A1<A2, looks like pac man
def i_wedge(x, y, A1, A2):
    return 1.0 - wedge(x, y, A1, A2)


# masks a ring with innerRadius and outerRadius
def ring(x, y, innerRadius, outerRadius):
    return geo_circle(x, y, outerRadius) * geo_hole(x, y, innerRadius)


def square_emission_space(x, y, nmode, phistart, duty):
    return h(
        (duty * TWOPI / nmode)
        - mod_f(np.arctan2(y, x) - (phistart / nmode), TWOPI / nmode)
    )


# **************************************************
#        Space-Time Functions
# **************************************************

# sine wave current emission
# freq: is the frequency
# nmode: is the number of periods accross 2pi
# phistart: is the phase where 2pi rotates 2pi/NMODE
def sine_emission(x, y, t, freq, nmode, phistart):
    return 0.5 + 0.5 * np.sin(
        (-TWOPI * freq) * t + nmode * np.arctan2(y, x) - phistart
    )


# this function starts with a phase offset and advances foward to phiStart
def sine_emission_advance(
    x, y, t, freq, nmode, phistart, phiAdvance, tauAdvance, tStartAdvance
):
    return 0.5 + 0.5 * np.sin(
        (-TWOPI * freq) * t
        + nmode * np.arctan2(y, x)
        - phistart
        + phiAdvance * simple_decay(t - tStartAdvance, tauAdvance)
    )


# square wave current emission
# freq: is the frequency
# nmode: is the number of periods accross 2pi
# phistart: is the phase where 2pi rotates 2pi/NMODE
# duty: is the duty cycle

# This implementation uses floored mod to work.
def square_emission(x, y, t, freq, nmode, phistart, duty):
    return h(
        (duty * TWOPI / nmode)
        - mod_f(
            (np.arctan2(y, x) - (phistart / nmode)) - (TWOPI / nmode * freq) * t,
            TWOPI / nmode,
        )
    )


# the following uses truncated mod along with abs to work
def square_emission_t(x, y, t, freq, nmode, phistart, duty):
    return h(
        (duty * TWOPI / nmode)
        - np.abs(
            mod_t(
                (np.arctan2(y, x) + (TWOPI - phistart / nmode))
                - (TWOPI / nmode * freq) * t,
                TWOPI / nmode,
            )
        )
    )


# this function is calibrated to have peak at the sine peak
def square_emission_sine_peak(x, y, t, freq, nmode, phistart, duty):
    return square_emission(
        x, y, t, freq, nmode, TWOPI + PI * (0.5 - duty) - phistart, duty
    )


def sine_pulse_emission(x, y, t, freq, nmode, phistart, duty):
    return (
        np.sin(
            np.maximum(
                0.0,
                np.minimum(
                    PI,
                    mod_f(
                        (0.5 * nmode / duty) * np.arctan2(y, x)
                        - (0.5 * phistart / duty)
                        - (PI * freq / duty) * t,
                        PI / duty,
                    ),
                ),
            )
        )
        ** 2
    )


# --------------------------------------
# exite modes in cylindrical geometry
# --------------------------------------

# Ax component of phi: Ax = Arho*cos(phi)-Aphi*sin(phi), Arho=0
def phi_current_1(x, y):
    return -np.sqrt(x**2 + y**2) * np.sin(np.arctan2(y, x))


# Ay component of phi: Ay = Arho*sin(phi)+Aphi*cos(phi), Arho=0
def phi_current_2(x, y):
    return np.sqrt(x**2 + y**2) * np.cos(np.arctan2(y, x))


# function to create a current in phi direction with a mode
# n: mode to excite, phiOffset: starting angle
def moding_current_1(x, y, n, phiOffset):
    return phi_current_1(x, y) * np.sin(n * np.arctan2(y, x) + PI / 2.0 + n * phiOffset)


def moding_current_2(x, y, n, phiOffset):
    return phi_current_2(x, y) * np.sin(n * np.arctan2(y, x) + PI / 2.0 + n * phiOffset)


# **************************************************
#        Conversion Functions
# **************************************************
def get_radius(x, y):
    return np.sqrt(x**2 + y**2)


# **************************************************
#        Utility Functions
# **************************************************
def div0(a, b):
    return a / (b + 1e-20) * (b != 0)


def div1(a, b):
    return a / (b + 1e-10)


def sign(a):
    return div1(a, np.abs(a))


def atan_2pi(y, x):
    return mod_f(np.arctan2(y, x) + TWOPI, TWOPI)


# floored mod, VSim uses truncated
def mod_f(a, b):
    return a - np.floor(a / b) * b


def mod_t(a, b):
    return a - np.trunc(a / b) * b


def angle_2pi(A):
    return mod_f(A + TWOPI, TWOPI)