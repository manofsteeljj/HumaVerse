import random
import math
import pandas as pd


class Organ:
    def __init__(self, name: str):
        self.name = name
        self.health = 1.0  # 1 = perfect, 0 = failure

    def update(self, sim):
        pass


class Heart(Organ):
    def __init__(self):
        super().__init__("Heart")
        self.hr = 70  # bpm
        self.co = 5.0  # L/min

    def update(self, sim):
        # Heart rate varies with activity, fever, and health
        self.hr = 70 + 30 * sim.activity_level + 20 * sim.fever_level
        self.hr *= self.health
        # Cardiac output = HR * stroke volume factor
        self.co = (self.hr / 70.0) * 5.0 * self.health


class Lungs(Organ):
    def __init__(self):
        super().__init__("Lungs")
        self.sao2 = 0.98

    def update(self, sim):
        # SaO2 falls with pulmonary damage or low CO
        self.sao2 = 0.98 * self.health * (0.5 + 0.5 * sim.heart.co / 5.0)


class Brain(Organ):
    def __init__(self):
        super().__init__("Brain")

    def update(self, sim):
        # Brain depends on perfusion (MAP)
        if sim.map < 60:
            self.health -= 0.001  # ischemic injury
        self.health = max(0.0, self.health)


class Liver(Organ):
    def __init__(self):
        super().__init__("Liver")

    def update(self, sim):
        # liver regulates glucose
        if self.health < 0.5:
            sim.glucose *= 0.99


class Disease:
    def apply(self, sim):
        pass


class ViralInfection(Disease):
    def __init__(self, severity=0.3, replication_rate=0.01):
        self.severity = severity
        self.replication_rate = replication_rate
        self.active = True

    def apply(self, sim):
        if not self.active:
            return
        # Fever
        sim.fever_level += self.severity * 0.05
        sim.fever_level = min(sim.fever_level, 1.0)
        # Lung damage
        sim.lungs.health -= self.severity * 0.002
        sim.lungs.health = max(0.0, sim.lungs.health)
        # Glucose disturbance
        sim.glucose *= 1 + 0.001 * self.severity
        # Replication
        self.severity *= (1 + self.replication_rate)


class Treatment:
    def apply(self, sim):
        pass


class Antiviral(Treatment):
    def __init__(self, potency=0.5):
        self.potency = potency

    def apply(self, sim):
        for d in sim.diseases:
            if isinstance(d, ViralInfection):
                d.severity *= (1 - 0.1 * self.potency)


class Vasopressor(Treatment):
    def __init__(self, potency=0.5):
        self.potency = potency

    def apply(self, sim):
        sim.map += 10 * self.potency


class Simulation:
    def __init__(self):
        self.t = 0.0  # minutes
        self.heart = Heart()
        self.lungs = Lungs()
        self.brain = Brain()
        self.liver = Liver()

        self.map = 90.0
        self.glucose = 5.0
        self.core_temp = 37.0
        self.activity_level = 0.0

        self.fever_level = 0.0
        self.diseases = []
        self.treatments = []

    def step(self, dt=1.0):
        self.t += dt
        # Reset MAP baseline
        self.map = 70 + (self.heart.co - 5.0) * 5
        # Update organs
        self.heart.update(self)
        self.lungs.update(self)
        self.brain.update(self)
        self.liver.update(self)
        # Apply diseases
        for d in self.diseases:
            d.apply(self)
        # Apply treatments
        for t in self.treatments:
            t.apply(self)
        # Temperature
        self.core_temp = 37.0 + 2.0 * self.fever_level

    def add_disease(self, disease):
        self.diseases.append(disease)

    def add_treatment(self, treatment):
        self.treatments.append(treatment)

    def run(self, minutes=60, interventions=None):
        snapshots = []
        iv_idx = 0
        if interventions is None:
            interventions = []

        for minute in range(minutes):
            # Check interventions
            while iv_idx < len(interventions) and minute >= interventions[iv_idx][0]:
                _, fn = interventions[iv_idx]
                fn(self)
                iv_idx += 1

            self.step(dt=1.0)

            snapshots.append({
                "t_min": minute,
                "HR_bpm": self.heart.hr,
                "MAP": self.map,
                "CO_L_per_min": self.heart.co,
                "SaO2": self.lungs.sao2,
                "glucose_mmol_L": self.glucose,
                "core_temp_C": self.core_temp,
                "activity_level": self.activity_level,
                "pulmonary_damage": 1 - self.lungs.health,
                "fever_level": self.fever_level,
            })
        return pd.DataFrame(snapshots)


if __name__ == "__main__":
    sim = Simulation()

    # Example interventions
    def introduce_virus(sim: Simulation):
        print(f"[INTERVENTION] Virus at t={sim.t:.0f} min")
        sim.add_disease(ViralInfection(severity=0.4, replication_rate=0.02))

    def give_antiviral(sim: Simulation):
        print(f"[INTERVENTION] Antiviral at t={sim.t:.0f} min")
        sim.add_treatment(Antiviral(potency=0.8))

    def give_vasopressor(sim: Simulation):
        print(f"[INTERVENTION] Vasopressor at t={sim.t:.0f} min")
        sim.add_treatment(Vasopressor(potency=1.0))

    interventions = [
        (5, introduce_virus),
        (20, give_antiviral),
        (30, give_vasopressor),
    ]

    snapshots = sim.run(minutes=10080, interventions=interventions)

    print("min  HR  MAP   CO   SaO2  Glu  Temp  Act  PulmDmg  Fever")
    for _, row in snapshots.iterrows():
        print(
            f"{row['t_min']:.0f}  "
            f"{row['HR_bpm']:.0f}  "
            f"{row['MAP']:5.1f}  "
            f"{row['CO_L_per_min']:4.2f}  "
            f"{row['SaO2']:.2f}  "
            f"{row['glucose_mmol_L']:.2f}  "
            f"{row['core_temp_C']:.2f}  "
            f"{row['activity_level']:.2f}  "
            f"{row['pulmonary_damage']:.2f}  "
            f"{row['fever_level']:.2f}"
        )

    print("\nDemo complete. You can modify diseases, treatments, or run longer durations.")
