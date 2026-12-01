# minime-agents

The agents plugin of [minime](https://github.com/chewcorp/minime): recruit and onboard an agent like a new colleague: a written brief, its role and routines, a checked statechart for every wake, and a trial that shows each safeguard still fires. Stages: `brief` → `role` → `routines` → `chart-duties` → `trial`, routed by `recruit`. To judge whether behaviour should be a skill, a script or a hook, run [skill-librarian](skills/skill-librarian/SKILL.md). See [AGENTS.md](AGENTS.md) for layout and development, [INTENT.md](INTENT.md) for purpose, and [the failure catalogue](skills/recruit/references/failure-catalogue.md) for what each control is for.

Vendored into the minime marketplace. MIT License. See [LICENSE](LICENSE).
