# Selected C3-RC nominal noise supplement

Two cases at TT, 27 °C, VDD 1.80 V and 0.60 V common mode. The ideal 500 nA sink and unity-follower connection match the archived automatic-RC noise fixtures. Both external source and feedback series impedances are 0 Ω. Output noise is at Vout; input noise is referred to Vsignal through the simulated follower transfer. The 1 Hz–1 MHz sweep uses 200 points per decade. This supplement does not extend the qualification envelope.

The primary RMS values are ngspice's integrated noise2 results, matching the convention used in the earlier report. The CSVs contain amplitude spectral densities in V/√Hz; the independent grid check squares the densities before integrating over frequency and takes the square root. Input-grid RMS differs from ngspice's integrated input-referred value by up to 0.58% here; the earlier saved spectra show the same difference under the same integration methods. Output-grid RMS agrees within 0.002%. The two comparable ngspice totals changed by about +0.019 µV input-referred and −0.015 to −0.016 µV output-referred relative to the earlier automatic RC.

Both cases completed with 1,201 valid spectral points and the expected nominal bias. Ngspice issued one multiplier-hierarchy diagnostic per deck load and the same source/drain conductance resets as in the earlier noise logs. Raw logs remain local. The selected subcircuit is used without edits or an added hierarchical multiplier. Dominant contributors are outside this supplement.

## Replay

From this directory, with ngspice 47 and Python 3 installed:

    python3 run.py --pdk "$SKY130A" --rc ../../design/extraction/distributed_rc.spice --output /tmp/ota-c3-noise
    python3 summarize.py /tmp/ota-c3-noise /tmp/ota-c3-noise-summary

Use SKY130A Ciel revision 1689ac3f2dc763876eaf967227c7dfe831b031ae. The runner checks the existing RC SHA-256 and the supplied model entry hashes. Model dependencies must be available in the external installation. No installed model, deck or third-party source is included. The archive-fixtures.sha file records the source fixture identities.
