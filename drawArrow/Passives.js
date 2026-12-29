class SkillDrop {
	constructor(x, y, skill) {
		this.x = x;
		this.y = y;
		this.dmt = 22;
		this.skill = skill;
	}

	show() {
		// Flutua acima do chão, com um facho de luz para não sumir no cenário
		const up = 14 + Math.sin(ticks / 14 + this.x) * 2.5, x = Math.round(this.x);
		drawShadow(x, this.y, 9 - up / 10);
		light(x, this.y - up, 34, '255,220,120', 0.42 + 0.12 * Math.sin(ticks / 12));
		light(x, this.y, 16, '255,220,120', 0.3);
		drawSprite(img.drop, SKILLS.indexOf(this.skill), x, Math.round(this.y - up));
	}
}

// Sorteia uma skill e um lugar onde o player consegue chegar
function dropSkill() {
	// Escudo não acumula: não sorteia outro se já tem um guardado ou no chão
	const noShield = player.skills.shield || drops.some(d => d.skill.id === 'shield');
	const options = SKILLS.filter(s => s.id !== 'shield' || !noShield);
	let pick = random(0, options.reduce((sum, s) => sum + s.chance, 0));
	const skill = options.find(s => (pick -= s.chance) < 0) || options[0];
	let x, y;
	do {
		x = random(20, W - 20);
		y = random(70, H - 20);		// Abaixo do placar
	} while (map.touchesWall(x, y, 14) || !map.reachable(x, y));
	drops.push(new SkillDrop(x, y, skill));
}

////////////////////////////////////////////////////////////////
function detectCollisions() {
	// Flechas do player x inimigos
	for (const a of arrows) {
		for (const e of enemies) {
			if (e.life <= 0 || (a.hits && a.hits.has(e)) || !e.touches(a)) continue;
			hits++;
			e.takeHit(a.isSpecial ? 3 : 1);
			if (e.life <= 0) {
				enemiesK++;
				e.die();
				lastKill = { enemy: e, arrow: a, at: ticks };
			}
			if (a.isSpecial) a.hits.add(e);
			else {
				a.isFlying = false;
				break;
			}
		}
	}
	removeIf(arrows, a => !a.isFlying);
	removeIf(enemies, e => e.life <= 0);

	// Skills no chão
	removeIf(drops, d => {
		if (!circleCircle(player, d)) return false;
		player.gain(d.skill);
		currentScore += 3;
		skillsPicked++;
		return true;
	});

	// Player x flechas inimigas e inimigos
	removeIf(enemyArrows, a => {
		if (!circleCircle(a, player)) return false;
		player.hurt();
		return mode === 'play';	// A flecha que matou fica na cena congelada
	});
	if (enemies.some(e => e.touches(player))) player.hurt();
}

function circleSquare(c, s) {
	const r = s.dmt / 2;
	const dx = c.x - clamp(c.x, s.x - r, s.x + r);
	const dy = c.y - clamp(c.y, s.y - r, s.y + r);
	return dx * dx + dy * dy <= c.dmt * c.dmt / 4;
}

function circleCircle(a, b) {
	const dx = a.x - b.x, dy = a.y - b.y, r = (a.dmt + b.dmt) / 2;
	return dx * dx + dy * dy < r * r;
}

// Distância de p até o segmento que sai de o na direção angle, de from até to
function distanceToSegment(p, o, angle, from, to) {
	const c = Math.cos(angle), s = Math.sin(angle);
	const t = clamp((p.x - o.x) * c + (p.y - o.y) * s, from, to);
	return Math.hypot(p.x - o.x - c * t, p.y - o.y - s * t);
}

// Gira a até b pelo lado mais curto, no máximo step por vez
function turn(a, b, step) {
	const d = Math.atan2(Math.sin(b - a), Math.cos(b - a));
	return a + clamp(d, -step, step);
}

// Remove sem pular elemento (o splice dentro do for pulava o próximo)
function removeIf(list, test) {
	let n = 0;
	for (const item of list) if (!test(item)) list[n++] = item;
	list.length = n;
}
