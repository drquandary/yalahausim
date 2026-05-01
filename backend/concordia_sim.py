from typing import List, Dict, Optional
import random
import math

# ── Life stage constants ─────────────────────────────────────────────────────
INFANT    = "infant"     # age 0-4   – needs caregiver, consumes food
CHILD     = "child"      # age 5-12  – learns, collects, light tasks
ADOLESCENT= "adolescent" # age 13-17 – training, apprentice farming
ADULT     = "adult"      # age 18-50 – full participation
ELDER     = "elder"      # age 51+   – advises, reduced labour

# Ticks-per-year: 100 ticks = 1 simulated year
TICKS_PER_YEAR = 100

# Known archaeological site names from the Yalahau region
SITE_NAMES = [
    "T'isil", "San Cosmé", "Naranjal", "El Eden",
    "Victoria", "San Ángel",
]

MAYA_NAMES = [
    "Balam","Ixchel","Kinich","Chaac","Zac","Apuch",
    "Nojpat","Cizin","Kukulkan","Yum","Sac","Ahau",
    "Ek","Ixik","Chan","Koh","Muluc","Chuen","Cib","Caban",
]

def _life_stage(age: int) -> str:
    if age < 5:   return INFANT
    if age < 13:  return CHILD
    if age < 18:  return ADOLESCENT
    if age < 51:  return ADULT
    return ELDER

def _capacity_factor(stage: str) -> float:
    """How much of full adult labour this stage contributes."""
    return {INFANT: 0.0, CHILD: 0.2, ADOLESCENT: 0.6, ADULT: 1.0, ELDER: 0.4}[stage]

def _food_cost(stage: str) -> float:
    """Food consumed per tick."""
    return {INFANT: 0.3, CHILD: 0.4, ADOLESCENT: 0.5, ADULT: 0.6, ELDER: 0.4}[stage]

# ── Main simulation class ────────────────────────────────────────────────────
class YalahauConcordiaSim:
    def __init__(self):
        self.tick       = 0
        self.grid_size  = 20
        self._next_agent_id = 0

        # ── Grid cells ──────────────────────────────────────────────────────
        self.cells: List[Dict] = []
        for x in range(self.grid_size):
            for y in range(self.grid_size):
                zone = 0
                if (x - 10)**2 + (y - 10)**2 < 45:
                    zone = 1
                elif (x == 3 and y == 3) or (x == 17 and y == 15) or (x == 12 and y == 4):
                    zone = 2
                self.cells.append({
                    "x": x, "y": y,
                    "type": zone,
                    "inundated": zone == 1,
                    "resources": {"periphyton": random.randint(0, 5) if zone == 1 else 0},
                    "fertility": 100 if zone == 0 else 0,
                })

        # ── Sites ───────────────────────────────────────────────────────────
        self.sites: List[Dict] = []
        self._place_initial_sites()

        # ── Agents (spawned from sites) ─────────────────────────────────────
        self.agents: List[Dict] = []
        for site in self.sites:
            self._spawn_founder_family(site)

        # ── Environment state ───────────────────────────────────────────────
        self.environment: Dict = {
            "season": "wet",
            "precipitation": 100,
            "cells": self.cells,
            "metrics": self._fresh_metrics(),
        }

    # ── Helpers ─────────────────────────────────────────────────────────────

    def _fresh_metrics(self) -> Dict:
        return {
            "swidden_calories": 0,
            "periphyton_calories": 0,
            "swidden_population": 0,
            "periphyton_population": 0,
            "total_trade_events": 0,
            "births": 0,
            "deaths": 0,
        }

    def _next_id(self) -> str:
        aid = f"agent_{self._next_agent_id}"
        self._next_agent_id += 1
        return aid

    def get_cell(self, x: int, y: int) -> Optional[Dict]:
        if 0 <= x < self.grid_size and 0 <= y < self.grid_size:
            return self.cells[x * self.grid_size + y]
        return None

    def _is_adjacent_to_wetland(self, x: int, y: int) -> bool:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                c = self.get_cell(x + dx, y + dy)
                if c and c["type"] == 1:
                    return True
        return False

    # ── Site placement ───────────────────────────────────────────────────────

    def _place_initial_sites(self):
        candidates = [
            (c["x"], c["y"]) for c in self.cells
            if c["type"] == 0 and self._is_adjacent_to_wetland(c["x"], c["y"])
        ]
        random.shuffle(candidates)

        placed: List[tuple] = []
        idx = 0
        for cx, cy in candidates:
            if idx >= 4:
                break
            if any(math.dist((cx, cy), p) < 4 for p in placed):
                continue
            self.sites.append({
                "id": f"site_{idx}",
                "name": SITE_NAMES[idx],
                "x": cx, "y": cy,
                "population": 0,          # will be set by spawn
                "food_stores": 80.0,
                "agriculture_level": random.randint(30, 60),
                "buildings": {"huts": 2, "granary": 0, "temple": 0, "garden": 1},
                "trade_partners": [],
                "birth_buffer": 0.0,      # fractional births accumulate here
            })
            placed.append((cx, cy))
            idx += 1

    # ── Agent spawning ───────────────────────────────────────────────────────

    def _make_agent(self, site: Dict, age: int, strategy: str, name: str = "") -> Dict:
        nm = name or random.choice(MAYA_NAMES)
        stage = _life_stage(age)
        plot_x, plot_y = site["x"], site["y"]
        # offset plot slightly so agents farm nearby cells not the site centre
        plot_x = min(self.grid_size - 1, max(0, plot_x + random.randint(-2, 2)))
        plot_y = min(self.grid_size - 1, max(0, plot_y + random.randint(-2, 2)))
        return {
            "id": self._next_id(),
            "name": f"{nm}",
            "site_id": site["id"],
            "site_name": site["name"],
            "x": site["x"], "y": site["y"],
            "age": age,                        # in simulated years (100 ticks)
            "age_ticks": 0,                    # ticks since last birthday
            "life_stage": stage,
            "health": 100,
            "action": "resting",
            "strategy": strategy,
            "calories_produced": 0,
            "inventory": {"periphyton": 0, "rock": 0},
            "plot_x": plot_x, "plot_y": plot_y,
            "caregiver_id": "",               # infant: who is caring for them
        }

    def _spawn_founder_family(self, site: Dict):
        """Seed each settlement with a small founding family."""
        strategies = ["swidden", "periphyton"]
        # 2 adult couples (mixed strategy)
        for i in range(4):
            strat = strategies[i % 2]
            a = self._make_agent(site, age=random.randint(20, 35), strategy=strat)
            self.agents.append(a)
        # 2 children
        for _ in range(2):
            c = self._make_agent(site, age=random.randint(5, 12), strategy=random.choice(strategies))
            self.agents.append(c)
        # 1 elder
        e = self._make_agent(site, age=random.randint(55, 65), strategy="swidden")
        self.agents.append(e)
        self._update_site_population(site)

    def _update_site_population(self, site: Dict):
        site["population"] = len([a for a in self.agents
                                   if a["site_id"] == site["id"] and a["health"] > 0])

    # ── Main simulation step ─────────────────────────────────────────────────

    def step(self):
        self.tick += 1
        year_tick = self.tick % TICKS_PER_YEAR

        # ── Season ──────────────────────────────────────────────────────────
        if year_tick == 0:
            self.environment["season"] = "wet"
            self.environment["precipitation"] = 100
            for cell in self.cells:
                if cell["type"] == 1:
                    cell["inundated"] = True
                    cell["resources"]["periphyton"] += random.randint(1, 3)
            # Birthday tick: age all agents by 1 year
            self._age_agents()

        elif year_tick == 60:
            self.environment["season"] = "dry"

        if self.environment["season"] == "dry":
            self.environment["precipitation"] = max(0, self.environment["precipitation"] - 2)
            if self.environment["precipitation"] < 30:
                wet = [c for c in self.cells if c["type"] == 1 and c["inundated"]]
                if wet:
                    random.choice(wet)["inundated"] = False

        # ── Site logic ──────────────────────────────────────────────────────
        self._step_sites()

        # ── Agent logic ─────────────────────────────────────────────────────
        for agent in self.agents:
            if agent["health"] <= 0:
                agent["action"] = "dead"
                continue
            self._step_agent(agent)

        # ── Remove dead agents ───────────────────────────────────────────────
        self.agents = [a for a in self.agents if a["health"] > 0]

        # ── Update metrics ──────────────────────────────────────────────────
        alive = [a for a in self.agents if a["health"] > 0]
        self.environment["metrics"]["swidden_population"]   = len([a for a in alive if a["strategy"] == "swidden"])
        self.environment["metrics"]["periphyton_population"]= len([a for a in alive if a["strategy"] == "periphyton"])
        for site in self.sites:
            self._update_site_population(site)

    # ── Aging and birth ──────────────────────────────────────────────────────

    def _age_agents(self):
        for agent in self.agents:
            if agent["health"] <= 0:
                continue
            agent["age"] += 1
            agent["life_stage"] = _life_stage(agent["age"])
            # Elders have reduced health ceiling
            if agent["life_stage"] == ELDER:
                agent["health"] = min(agent["health"], 80)
            # Natural death: probability rises steeply after 60
            if agent["age"] > 60:
                death_chance = (agent["age"] - 60) * 0.04
                if random.random() < death_chance:
                    agent["health"] = 0
                    agent["action"] = "died (old age)"
                    self.environment["metrics"]["deaths"] += 1

    def _try_birth(self, site: Dict):
        """Each site accumulates birth probability; when it crosses 1 a baby is born."""
        adults = [a for a in self.agents
                  if a["site_id"] == site["id"]
                  and a["life_stage"] == ADULT
                  and a["health"] > 0]
        if len(adults) < 2:
            return
        # Base birth rate ~0.04 per adult pair per 100 ticks (simulated ~4% annual)
        birth_rate = 0.04 * (len(adults) / 2) * (site["food_stores"] / 100.0)
        site["birth_buffer"] = site.get("birth_buffer", 0.0) + birth_rate
        while site["birth_buffer"] >= 1.0:
            site["birth_buffer"] -= 1.0
            # Find a (preferably female) adult caregiver
            caregiver = random.choice(adults)
            strat = random.choice([caregiver["strategy"], random.choice(["swidden","periphyton"])])
            baby = self._make_agent(site, age=0, strategy=strat)
            baby["caregiver_id"] = caregiver["id"]
            baby["action"] = "nursing"
            self.agents.append(baby)
            self.environment["metrics"]["births"] += 1

    # ── Site step ────────────────────────────────────────────────────────────

    def _step_sites(self):
        for site in self.sites:
            site["trade_partners"] = []

            # ── Agriculture: farm nearby upland cells ────────────────────
            adults = [a for a in self.agents
                      if a["site_id"] == site["id"] and a["life_stage"] in (ADULT, ADOLESCENT)]
            labour = sum(_capacity_factor(a["life_stage"]) for a in adults)
            food_produced = 0.0
            for dx in range(-2, 3):
                for dy in range(-2, 3):
                    cell = self.get_cell(site["x"] + dx, site["y"] + dy)
                    if cell and cell["type"] == 0 and cell["fertility"] > 5:
                        yield_val = 2.0 * (site["agriculture_level"] / 100.0) * (cell["fertility"] / 100.0) * min(1.0, labour / 2.0)
                        food_produced += yield_val
                        cell["fertility"] = max(0, cell["fertility"] - 1)
            site["food_stores"] += food_produced

            # ── Consumption by all residents ─────────────────────────────
            residents = [a for a in self.agents if a["site_id"] == site["id"] and a["health"] > 0]
            consumption = sum(_food_cost(a["life_stage"]) for a in residents)
            site["food_stores"] -= consumption

            # ── Starvation ────────────────────────────────────────────────
            if site["food_stores"] < 0:
                site["food_stores"] = 0
                # Hunger damages health
                for a in residents:
                    a["health"] = max(0, a["health"] - 5)
                    if a["health"] == 0:
                        a["action"] = "died (starvation)"
                        self.environment["metrics"]["deaths"] += 1
            else:
                # Slow health recovery when well-fed
                for a in residents:
                    if a["health"] < 100:
                        a["health"] = min(100, a["health"] + 1)

            # ── Agriculture level improves with practice ──────────────────
            if site["food_stores"] > 50 and site["agriculture_level"] < 100:
                site["agriculture_level"] = min(100, site["agriculture_level"] + 1)

            # ── Building upgrades at population milestones ────────────────
            pop = site["population"]
            if pop >= 10 and site["buildings"]["granary"] < 1:
                site["buildings"]["granary"] = 1
            if pop >= 15 and site["buildings"]["garden"] < 2:
                site["buildings"]["garden"] = 2
            if pop >= 20:
                site["buildings"]["huts"] = min(pop // 4, 10)
            if pop >= 25 and site["buildings"]["temple"] < 1:
                site["buildings"]["temple"] = 1

            # ── Births ────────────────────────────────────────────────────
            if site["food_stores"] > 20:
                self._try_birth(site)

        # ── Inter-site trade ─────────────────────────────────────────────
        TRADE_RANGE = 12
        for i, s1 in enumerate(self.sites):
            for j, s2 in enumerate(self.sites):
                if i >= j:
                    continue
                if math.dist((s1["x"], s1["y"]), (s2["x"], s2["y"])) > TRADE_RANGE:
                    continue
                surplus, deficit = (s1, s2) if s1["food_stores"] > s2["food_stores"] else (s2, s1)
                if surplus["food_stores"] > 60 and deficit["food_stores"] < 40:
                    amt = min(10.0, surplus["food_stores"] - 50)
                    surplus["food_stores"] -= amt
                    deficit["food_stores"] += amt
                    s1["trade_partners"].append(s2["id"])
                    s2["trade_partners"].append(s1["id"])
                    self.environment["metrics"]["total_trade_events"] += 1

    # ── Individual agent step ────────────────────────────────────────────────

    def _step_agent(self, agent: Dict):
        stage = agent["life_stage"]

        # ── Infant: stay near site, depend on caregiver ──────────────────
        if stage == INFANT:
            agent["action"] = "nursing"
            # Caregiver takes health penalty (reduces their labour)
            caregiver = next((a for a in self.agents if a["id"] == agent.get("caregiver_id")), None)
            if caregiver and caregiver["health"] > 0:
                caregiver["health"] = max(0, caregiver["health"] - 0.5)  # caregiving cost
            # Infant health tied to site food
            site = next((s for s in self.sites if s["id"] == agent["site_id"]), None)
            if site and site["food_stores"] < 5:
                agent["health"] = max(0, agent["health"] - 10)  # infants most vulnerable
            return

        # ── Child: light tasks, learning ────────────────────────────────
        if stage == CHILD:
            actions = ["foraging", "learning farming", "fetching water", "gathering periphyton"]
            agent["action"] = random.choice(actions)
            # Children do small amounts of periphyton gathering
            if agent["action"] == "gathering periphyton":
                site_cell = self.get_cell(agent["x"], agent["y"])
                if site_cell and site_cell["type"] == 1 and site_cell["resources"]["periphyton"] > 0:
                    site_cell["resources"]["periphyton"] -= 1
                    agent["inventory"]["periphyton"] += 1
            # Random walk close to site
            site = next((s for s in self.sites if s["id"] == agent["site_id"]), None)
            if site:
                dx = random.choice([-1, 0, 1])
                dy = random.choice([-1, 0, 1])
                agent["x"] = max(0, min(self.grid_size - 1, site["x"] + dx))
                agent["y"] = max(0, min(self.grid_size - 1, site["y"] + dy))
            return

        # ── Adolescent: apprentice farming, light construction ───────────
        if stage == ADOLESCENT:
            agent["action"] = random.choice(["apprentice farming", "building huts", "training", "garden tending"])
            # Apprentices deliver 60% of adult farm output
            home_plot = self.get_cell(agent["plot_x"], agent["plot_y"])
            if home_plot and home_plot["type"] == 0 and home_plot["fertility"] > 10:
                home_plot["fertility"] -= 2
                agent["health"] = min(100, agent["health"] + 2)
                cal = 6
                self.environment["metrics"]["swidden_calories" if agent["strategy"] == "swidden" else "periphyton_calories"] += cal
                agent["calories_produced"] += cal
            return

        # ── Elder: advising, light care, reduced output ──────────────────
        if stage == ELDER:
            agent["action"] = random.choice(["advising", "storytelling", "tending garden", "caring for infants"])
            if agent["action"] == "caring for infants":
                # Assign themselves as caregiver to an uncared-for infant
                orphan = next((a for a in self.agents
                               if a["life_stage"] == INFANT and not a.get("caregiver_id")
                               and a["site_id"] == agent["site_id"]), None)
                if orphan:
                    orphan["caregiver_id"] = agent["id"]
            return

        # ── Adult: full participation (original swidden/periphyton logic) ─
        agent["health"] -= 1
        home_plot = self.get_cell(agent["plot_x"], agent["plot_y"])
        current_cell = self.get_cell(agent["x"], agent["y"])

        if agent["strategy"] == "swidden":
            if home_plot and home_plot["fertility"] > 20:
                agent["action"] = "farming (swidden)"
                agent["x"], agent["y"] = agent["plot_x"], agent["plot_y"]
                home_plot["fertility"] -= 5
                agent["health"] = min(100, agent["health"] + 3)
                self.environment["metrics"]["swidden_calories"] += 10
                agent["calories_produced"] += 10
            else:
                agent["action"] = "seeking new plot"
                dx, dy = random.choice([-1, 0, 1]), random.choice([-1, 0, 1])
                agent["x"] = max(0, min(self.grid_size - 1, agent["x"] + dx))
                agent["y"] = max(0, min(self.grid_size - 1, agent["y"] + dy))
                potential = self.get_cell(agent["x"], agent["y"])
                if potential and potential["type"] == 0 and potential["fertility"] > 80:
                    agent["plot_x"], agent["plot_y"] = agent["x"], agent["y"]
                    agent["action"] = "clearing forest"
                    agent["health"] -= 5

        elif agent["strategy"] == "periphyton":
            if self.environment["season"] == "dry" and agent["inventory"]["periphyton"] < 5:
                agent["action"] = "harvesting periphyton"
                if current_cell and current_cell["type"] == 1 and not current_cell["inundated"] and current_cell["resources"]["periphyton"] > 0:
                    current_cell["resources"]["periphyton"] -= 1
                    agent["inventory"]["periphyton"] += 1
                    agent["health"] -= 2
                else:
                    dx, dy = random.choice([-1, 0, 1]), random.choice([-1, 0, 1])
                    agent["x"] = max(0, min(self.grid_size - 1, agent["x"] + dx))
                    agent["y"] = max(0, min(self.grid_size - 1, agent["y"] + dy))
            else:
                agent["x"], agent["y"] = agent["plot_x"], agent["plot_y"]
                if home_plot:
                    if agent["inventory"]["periphyton"] > 0 and home_plot["fertility"] < 80:
                        agent["action"] = "applying periphyton"
                        agent["inventory"]["periphyton"] -= 1
                        home_plot["fertility"] = min(100, home_plot["fertility"] + 30)
                    elif home_plot["fertility"] > 10:
                        agent["action"] = "farming (enriched)"
                        home_plot["fertility"] -= 3
                        agent["health"] = min(100, agent["health"] + 5)
                        self.environment["metrics"]["periphyton_calories"] += 15
                        agent["calories_produced"] += 15

    # ── Config loading ───────────────────────────────────────────────────────

    def load_config(self, config_data: Dict):
        if "agents" in config_data:
            self.agents = config_data["agents"]
            for a in self.agents:
                if "inventory"   not in a: a["inventory"]   = {"periphyton": 0, "rock": 0}
                if "strategy"    not in a: a["strategy"]     = "swidden"
                if "calories_produced" not in a: a["calories_produced"] = 0
                if "plot_x"      not in a: a["plot_x"]       = a["x"]
                if "plot_y"      not in a: a["plot_y"]       = a["y"]
                if "site_id"     not in a: a["site_id"]      = ""
                if "site_name"   not in a: a["site_name"]    = ""
                if "age"         not in a: a["age"]          = 25
                if "age_ticks"   not in a: a["age_ticks"]    = 0
                if "life_stage"  not in a: a["life_stage"]   = _life_stage(a["age"])
                if "caregiver_id" not in a: a["caregiver_id"] = ""
        if "sites" in config_data:
            self.sites = config_data["sites"]
            for s in self.sites:
                if "trade_partners" not in s: s["trade_partners"] = []
                if "buildings"      not in s: s["buildings"]      = {"huts":2,"granary":0,"temple":0,"garden":1}
                if "birth_buffer"   not in s: s["birth_buffer"]   = 0.0
        if "environment" in config_data:
            if "season" in config_data["environment"]:
                self.environment["season"] = config_data["environment"]["season"]
        if "tick" in config_data:
            self.tick = int(config_data["tick"])
        self.environment["metrics"] = self._fresh_metrics()

    # ── State snapshot ───────────────────────────────────────────────────────

    def get_state(self) -> Dict:
        return {
            "tick":        self.tick,
            "agents":      self.agents,
            "sites":       self.sites,
            "environment": self.environment,
        }
