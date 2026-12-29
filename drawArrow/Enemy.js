// Cor dos cacos de cada inimigo, além dos ossos
const DEBRIS = { soldier: '#d9935a', archer: '#57bfae', lancer: '#9a78d6', mage: '#6f4cb0', knight: '#c8323c' };

class Enemy {
	constructor(x, y, type = 'soldier') {
		this.x = this.px = x;
		this.y = this.py = y;
		this.type = type;
		this.tune = TUNE[type];		// Velocidade, hit box etc. ficam em Tuning.js
		this.life = this.maxLife = this.tune.life;
		this.score = 1;
		this.bonus = 0;			// Velocidade extra dada pela aura do mago
		this.angle = 0;
		this.hitAt = -99;		// Última flechada (clarão)
		this.tall = 48;			// Altura do desenho, para a barra de vida
		this.debris = ['#ece3c9', '#c9bda8', '#958a8c', DEBRIS[type]];
		this.phase = Math.floor(random(0, 60));	// Para não marcharem todos no mesmo passo
	}

	get dmt() {
		return this.tune.hitbox;
	}

	behavior() {
		this.walk();
	}

	walk() {
		const goal = this.walkGoal();
		const dx = goal.x - this.x, dy = goal.y - this.y;
		const d = Math.hypot(dx, dy) || 1;
		const v = perTick(this.tune.speed) + this.bonus;
		const sep = this.separate();
		const { wallSpace } = this.tune;
		if (wallSpace) {
			const away = map.awayFromWalls(this, wallSpace);
			// Só desvia para o lado: a parte que o empurraria para trás faria ele travar no obstáculo
			const back = Math.min((away.x * dx + away.y * dy) / d, 0);
			away.x -= back * dx / d;
			away.y -= back * dy / d;
			sep.x += away.x * v * 0.8;
			sep.y += away.y * v * 0.8;
		}
		if (d > 1) this.angle = turn(this.angle, Math.atan2(dy, dx), 0.18);
		this.x += dx / d * v + sep.x;
		this.y += dy / d * v + sep.y;
		this.collide();
	}

	walkGoal() {
		return map.wayTo(this, player);
	}

	// Sai de dentro da parede. Devolve true se encostou
	collide() {
		return map.push(this);
	}

	// A "separação" dos boids: empurra para longe dos vizinhos, para não virar um bolo só
	separate() {
		let x = 0, y = 0;
		for (const other of enemies) {
			const dx = this.x - other.x, dy = this.y - other.y;
			const d2 = dx * dx + dy * dy, min = (this.tune.space + other.tune.space) / 2;
			if (d2 > 0 && d2 < min * min) {
				const d = Math.sqrt(d2);
				x += dx / d;
				y += dy / d;
			}
		}
		return { x, y };
	}

	distanceToPlayer() {
		return Math.hypot(player.x - this.x, player.y - this.y);
	}

	angleToPlayer() {
		return Math.atan2(player.y - this.y, player.x - this.x);
	}

	// Encostou em c (flecha ou player)?
	touches(c) {
		return circleSquare(c, this);
	}

	takeHit(damage) {
		this.life -= damage;
		this.hitAt = ticks;
		if (this.life > 0) burst(this.x, this.y, 22, 6, this.debris, 0.8);
	}

	knockBack(nx, ny) {
		for (let i = 0; i < 6; i++) { // Aos poucos, para não atravessar parede
			this.x += nx * 9;
			this.y += ny * 9;
			map.push(this);
		}
	}

	// [tabela de quadros, número do quadro]
	sprite() {
		return ['soldier', this.walkFrame()];
	}

	walkFrame() {
		return Math.floor((ticks + this.phase) / 7) % 6;
	}

	// Aviso desenhado no chão, embaixo de todo mundo
	showWarning() { }

	show(k) {
		const [x, y] = middle(this, k), [sheet, frame] = this.sprite();
		this.showShadow(x, y);
		drawUnit(sheet, frame, x, y, this.angle);
		const hurt = FLASH - (ticks - this.hitAt);
		if (hurt > 0 && hurt < FLASH) drawFlash(sheet, frame, x, y, this.angle, '#fff3d6', hurt / FLASH);
		if (this.maxLife > 1 && this.life < this.maxLife) drawBar(x, y - this.tall, 34, Math.max(this.life, 0) / this.maxLife, '#ff4a3c');
	}

	showShadow(x, y) {
		drawShadow(x, y, 11);
	}

	die() {
		currentScore += this.score;
		burst(this.x, this.y, 18, 14, this.debris, 1);
		dust(this.x, this.y, 5);
	}
}

//////////////////////////////////////////////////////////////////
class Archer extends Enemy {
	constructor(x, y, type = 'archer') {
		super(x, y, type);
		this.cooldown = seconds(this.tune.cooldown);	// Entra em campo sem poder atirar
		this.aiming = false;
		this.score = 3;
	}

	behavior() {
		if (this.cooldown > 0) this.cooldown--;
		// Só para e atira se não tiver parede no meio
		const sees = this.distanceToPlayer() <= this.tune.range && map.clear(this, player, map.tall, 3);
		// Acabou de te ver: sempre leva um tempo mirando antes do primeiro tiro
		if (sees && !this.aiming) this.cooldown = Math.max(this.cooldown, seconds(this.tune.aim));
		this.aiming = sees;
		if (!this.aiming) this.walk();
		else {
			this.angle = this.angleToPlayer();
			if (this.cooldown === 0) {
				this.shoot();
				this.cooldown = seconds(this.tune.cooldown);
			}
		}
	}

	shoot() {
		const arrow = new Arrow(this.x, this.y, this.angle, perTick(this.tune.arrowSpeed), this.tune.arrowHitbox);
		arrow.isEnemy = true;
		enemyArrows.push(arrow);
	}

	sprite() {
		return ['archer', this.aiming ? this.aimFrame() : this.walkFrame()];
	}

	// Puxa a corda (ou carrega a magia) no último meio segundo antes do tiro
	aimFrame() {
		return this.cooldown < seconds(0.5) ? 7 : 6;
	}
}

//////////////////////////////////////////////////////////////////
// Chega perto, mira e investe com a lança. Depois que mirou, sempre completa o golpe.
// Em seguida descansa, volta a perseguir como os outros e só então pode atacar de novo
class Lancer extends Enemy {
	constructor(x, y) {
		super(x, y, 'lancer');
		this.state = 'walk';
		this.timer = 0;
		this.score = 2;
	}

	behavior() {
		const t = this.tune;
		if (this.timer > 0) this.timer--;
		switch (this.state) {
			case 'walk':
				if (this.timer === 0 && this.distanceToPlayer() < t.range && this.isFacing() && map.clear(this, player, map.solid, 3)) this.setState('windup', t.aim);
				else this.walk();
				break;
			case 'windup':	// Parado, gira a mira até o player. A investida sai na direção em que a mira parou
				this.angle = turn(this.angle, this.aimAngle(), radians(perTick(t.turnSpeed)));
				if (this.timer === 0) this.setState('thrust', t.attackTime);
				break;
			case 'thrust':
				this.advance(perTick(t.attackSpeed));
				if (this.spearHits()) player.hurt();
				if (this.timer === 0) this.setState('recover', t.rest);
				break;
			case 'recover':
				if (this.timer === 0) this.setState('walk', t.follow);
		}
	}

	setState(state, time) {
		this.state = state;
		this.timer = seconds(time);
	}

	advance(v) {
		const n = Math.ceil(v / 5);
		for (let i = 0; i < n; i++) { // Em pedaços pequenos, para não atravessar quina de parede
			this.x += Math.cos(this.angle) * v / n;
			this.y += Math.sin(this.angle) * v / n;
			map.push(this);
		}
	}

	// Só começa a mirar já virado para o player; senão continua andando até se ajeitar
	isFacing() {
		return Math.cos(this.angleToPlayer() - this.angle) > 0.96;
	}

	aimAngle() {
		const { reach, attackSpeed, lead } = this.tune;
		const time = lead * Math.max(this.distanceToPlayer() - reach, 0) / perTick(attackSpeed);
		const vx = player.x - player.px, vy = player.y - player.py;
		return Math.atan2(player.y + vy * time - this.y, player.x + vx * time - this.x);
	}

	spearHits() {
		return distanceToSegment(player, this, this.angle, 0, this.tune.reach) < (player.dmt + this.tune.spearWidth) / 2;
	}

	knockBack(nx, ny) {
		super.knockBack(nx, ny);
		this.setState('recover', this.tune.rest);
	}

	sprite() {
		return ['lancer', this.state === 'windup' ? 6 : this.state === 'thrust' ? 7 : this.walkFrame()];
	}

	showWarning() {
		const { reach, attackSpeed, attackTime } = this.tune;
		if (this.state === 'windup') drawLane(this.x, this.y, this.angle, 12, reach + attackSpeed * attackTime, 5);
	}
}

//////////////////////////////////////////////////////////////////
class Mage extends Archer {
	constructor(x, y) {
		super(x, y, 'mage');
		this.score = 50;
		this.tall = 72;
		// Enquanto vive, invoca reforços a cada 5 segundos e meio
		this.spawnP = addMinionSpawn(this, 5.5, { soldier: 3, archer: 1 });
	}

	behavior() {
		super.behavior();
		this.spawnP.x = this.x;
		this.spawnP.y = this.y;
	}

	aura() {
		for (const other of enemies) {
			if (other.type !== 'mage' && Math.hypot(other.x - this.x, other.y - this.y) < this.tune.auraRadius) other.bonus = perTick(this.tune.auraSpeed);
		}
	}

	knockBack() { }

	sprite() {
		return ['boss', this.aiming ? this.aimFrame() - 2 : Math.floor((ticks + this.phase) / 11) % 4];
	}

	show(k) {
		super.show(k);
		// O orbe do cajado brilha mais forte quando vai atirar
		const [x, y] = middle(this, k), hot = this.aiming && this.cooldown < seconds(0.5);
		light(x + Math.cos(this.angle + 0.8) * 12, y - 36, hot ? 40 : 24, '90,230,225', hot ? 0.9 : 0.55 + 0.1 * Math.sin(ticks / 12));
	}

	die() {
		super.die();
		this.spawnP.stop();
	}
}

//////////////////////////////////////////////////////////////////
// Chefe do jardim: de longe investe em linha reta, de perto varre em leque com a lança.
// Se bater numa parede na investida fica tonto e leva dano dobrado
const SWEEP_SHOW = 0.13;	// Por quanto tempo o desenho do leque fica na tela depois do golpe

class Knight extends Enemy {
	constructor(x, y) {
		super(x, y, 'knight');
		this.score = 60;
		this.state = 'walk';
		this.timer = seconds(1.5);		// Tempo até a primeira investida
		this.sweepWait = 0;				// Tempo até poder dar outro leque
		this.tall = 74;
		this.spawnP = addMinionSpawn(null, 6, { soldier: 1, lancer: 1 });
	}

	behavior() {
		const t = this.tune;
		if (this.timer > 0) this.timer--;
		if (this.sweepWait > 0) this.sweepWait--;
		switch (this.state) {
			case 'walk':
				if (this.distanceToPlayer() < t.sweepRange && map.clear(this, player, map.tall, 2)) {
					this.timer = 0;		// Alcançou: se o player fugir daqui, a investida já está pronta
					this.angle = turn(this.angle, this.angleToPlayer(), radians(perTick(t.turnSpeed)));
					if (this.sweepWait === 0) this.setState('sweepAim', t.sweepAim);
				}
				else if (this.timer === 0 && this.distanceToPlayer() > t.range && this.isFacing() && this.hasLane()) this.setState('windup', t.aim);
				else this.walk();
				break;
			case 'sweepAim':	// Acompanha o player na primeira metade e trava na segunda
				if (this.timer > seconds(t.sweepAim / 2)) this.angle = turn(this.angle, this.angleToPlayer(), radians(perTick(t.turnSpeed)));
				if (this.timer === 0) this.sweep();
				break;
			case 'sweep':		// O golpe já aconteceu; é só o desenho dele sumindo
				if (this.timer > 0) break;
				this.sweepWait = seconds(t.sweepRest);
				this.setState('walk', 0);
				break;
			case 'windup':	// Segue o player e trava a direção um pouco antes de sair. Não vira a mira para dentro de parede
				if (this.timer > seconds(t.lock) && this.hasLane()) this.angle = turn(this.angle, this.aimAngle(), radians(perTick(t.turnSpeed)));
				if (this.timer > 0) break;
				// Parede logo à frente, antes do player: desiste, se ajeita e tenta de novo
				if (map.freeRun(map.roomFor(this, this.halfWidth), this.angle, this.halfWidth - 1) < Math.min(t.runway, this.distanceToPlayer())) this.setState('walk', 0.4);
				else this.setState('charge', t.attackTime);
				break;
			case 'charge':
				this.charge();
				break;
			case 'stunned':
				if (this.timer === 0) this.setState('walk', t.rest * 0.8);
		}
	}

	// O leque inteiro acerta no mesmo instante
	sweep() {
		const hit = this.inSweep(player), half = radians(this.tune.sweepArc) / 2;
		this.setState('sweep', SWEEP_SHOW);
		// A lança aparece em cima de quem foi atingido, ou no fim do leque se não pegou ninguém
		this.blade = hit ? clamp(turn(0, this.angleToPlayer() - this.angle, Math.PI), -half, half) : -half;
		if (hit) player.hurt();
	}

	// Dentro do leque, contando o corpo do player, e sem parede no meio
	inSweep(p) {
		const { sweepReach, sweepArc } = this.tune, r = p.dmt / 2;
		const dx = p.x - this.x, dy = p.y - this.y, d = Math.hypot(dx, dy);
		if (d > sweepReach + r) return false;
		const side = Math.abs(turn(0, Math.atan2(dy, dx) - this.angle, Math.PI));
		return side < radians(sweepArc) / 2 + Math.asin(Math.min(r / Math.max(d, r), 1)) && map.clear(this, p, map.tall, 2);
	}

	get halfWidth() {
		return this.dmt / 2 + 4;
	}

	// Quem está colado na parede não deixa espaço para o cavalo passar pelo centro dele.
	// Então o alvo é o lugar mais perto do player em que o cavalo cabe: ainda pega nele, e corre paralelo à parede
	target() {
		return map.roomFor(player, this.halfWidth);
	}

	// Caminho reto até o alvo em que o cavalo inteiro passa
	hasLane() {
		return map.clear(map.roomFor(this, this.halfWidth), this.target(), map.solid, this.halfWidth - 1);
	}

	aimAngle() {
		const t = this.target();
		return Math.atan2(t.y - this.y, t.x - this.x);
	}

	isFacing() {
		return Math.cos(this.aimAngle() - this.angle) > 0.94;
	}

	walkGoal() {
		return map.wayTo(map.roomFor(this, this.halfWidth), this.target(), this.halfWidth - 1);
	}

	// O corpo é comprido: a garupa e o focinho também batem na parede, não só o centro
	collide() {
		const c = Math.cos(this.angle), s = Math.sin(this.angle);
		let touched = false;
		for (const d of [0, -14, 22]) {
			const x = this.x + c * d, y = this.y + s * d, p = { x, y };
			if (!map.push(p)) continue;
			touched = true;
			this.x += p.x - x;
			this.y += p.y - y;
		}
		return touched;
	}

	charge() {
		const v = perTick(this.tune.attackSpeed), n = Math.ceil(v / 5);
		for (let i = 0; i < n; i++) {
			const c = Math.cos(this.angle), s = Math.sin(this.angle), { x, y } = this;
			this.x += c * v / n;
			this.y += s * v / n;
			// De raspão ele desliza na parede; só fica tonto se a batida for de frente
			if (this.collide() && (this.x - x) * c + (this.y - y) * s < v / n * 0.5) {
				shake = 14;
				return this.setState('stunned', this.tune.stun);
			}
		}
		const out = this.x < 24 || this.x > W - 24 || this.y < 24 || this.y > H - 24;
		this.x = clamp(this.x, 24, W - 24);
		this.y = clamp(this.y, 24, H - 24);
		if (out && this.timer < seconds(this.tune.attackTime - 0.2) || this.timer === 0) this.setState('walk', this.tune.rest);
	}

	setState(state, time) {
		this.state = state;
		this.timer = seconds(time);
	}

	// O cavalo é comprido: testa ao longo do corpo, não num quadrado
	touches(c) {
		return distanceToSegment(c, this, this.angle, -16, 24) < (this.dmt + c.dmt) / 2;
	}

	takeHit(damage) {
		super.takeHit(this.state === 'stunned' ? damage * 2 : damage);
	}

	knockBack() { }

	sprite() {
		switch (this.state) {
			case 'windup': return ['knight', 6];
			case 'charge': return ['knight', 7 + Math.floor(ticks / 4) % 4];
			case 'stunned': return ['knight', 11];
			case 'sweepAim':
			case 'sweep': return ['knight', 12];
		}
		return ['knight', this.walkFrame()];
	}

	showShadow(x, y) {
		// Uma elipse só, comprida na direção do cavalo
		ctx.fillStyle = SHADE;
		ctx.beginPath();
		ctx.ellipse(x + Math.cos(this.angle) * 5 + 4, y + Math.sin(this.angle) * 5 + 1, 32, 12, this.angle, 0, Math.PI * 2);
		ctx.fill();
	}

	showWarning() {
		if (this.state === 'sweepAim') drawFan(this.x, this.y, this.angle, this.tune.sweepReach, radians(this.tune.sweepArc));
		if (this.state !== 'windup') return;
		// A faixa vai até onde ele vai parar: numa parede ou na borda
		let d = 40;
		const c = Math.cos(this.angle), s = Math.sin(this.angle);
		for (; d < 800; d += 8) {
			const x = this.x + c * d, y = this.y + s * d;
			if (x < 0 || x > W || y < 0 || y > H || map.solid[map.cell(x, y)]) break;
		}
		drawLane(this.x, this.y, this.angle, 40, d, this.dmt / 2);
	}

	show(k) {
		const swinging = this.state === 'sweepAim' || this.state === 'sweep';
		const { sweepReach, sweepArc } = this.tune, half = radians(sweepArc) / 2;
		const a = this.angle + (this.state === 'sweep' ? this.blade : half);
		// A lança solta aponta para qualquer lado: na frente do cavaleiro ou atrás dele, conforme o ângulo
		const lance = () => drawUnit('lance', 0, this.x + Math.cos(a) * (sweepReach - 82), this.y + Math.sin(a) * (sweepReach - 82), a, 16);
		if (this.state === 'sweep') this.showSwing(half);
		if (swinging && Math.sin(a) < 0) lance();
		super.show(k);
		if (swinging && Math.sin(a) >= 0) lance();
		const [x, y] = middle(this, k);
		if (this.state === 'windup' || this.state === 'charge') light(x + Math.cos(this.angle) * 28, y + Math.sin(this.angle) * 28 - 28, 22, '255,90,50', 0.55);
		if (this.state !== 'stunned') return;
		for (let i = 0; i < 3; i++) { // Estrelinhas de tonto
			const t = ticks / 12 + i * Math.PI * 2 / 3;
			star(x + Math.cos(t) * 18, y - 50 + Math.sin(t) * 6, 5, true);
		}
	}

	// O rastro do leque, clarão que some rápido
	showSwing(half) {
		const { sweepReach } = this.tune, y = this.y - 12, t = this.timer / seconds(SWEEP_SHOW);
		ctx.fillStyle = `rgba(255,246,226,${0.7 * t})`;
		ctx.beginPath();
		ctx.arc(this.x, y, sweepReach, this.angle - half, this.angle + half);
		ctx.arc(this.x, y, sweepReach * 0.5, this.angle + half, this.angle - half, true);
		ctx.fill();
		light(this.x + Math.cos(this.angle) * 50, y + Math.sin(this.angle) * 50, 80, '255,210,150', 0.5 * t);
	}

	die() {
		super.die();
		this.spawnP.stop();
	}
}

//////////////////////////////////////////////////////////////////
const ENEMY_TYPES = { soldier: Enemy, archer: Archer, lancer: Lancer, mage: Mage, knight: Knight };
const BOSSES = ['mage', 'knight'];
const ALERT_TIME = 1.5;		// Segundos de aviso antes de nascer

// Conta o tempo em passos do jogo, não em setInterval: pausou o jogo, pausou o spawn
class SpawnPoint {
	constructor(x, y, period, waves, minions) {
		this.x = x;
		this.y = y;
		this.period = period;			// segundos
		this.manyWaves = waves;
		this.minions = { ...minions };	// { soldier: 2, archer: 1 }
		this.restart();
	}

	restart() {
		this.wavesLeft = this.manyWaves;
		this.timer = seconds(this.period);
	}

	stop() {
		this.wavesLeft = 0;
	}

	get done() {
		return this.wavesLeft <= 0;
	}

	get hasBoss() {
		return BOSSES.some(b => this.minions[b]);
	}

	update() {
		if (this.done || --this.timer > 0) return;
		this.timer = seconds(this.period);
		this.wavesLeft--;
		for (const [type, amount] of Object.entries(this.minions)) {
			for (let i = 0; i < amount; i++) {
				const e = new ENEMY_TYPES[type](this.x + random(-10, 10), this.y + random(-10, 10));
				map.push(e);
				enemies.push(e);
			}
		}
		if (this.next) [this.x, this.y] = this.next();	// Já sorteia o próximo lugar, para o alerta avisar certo
	}

	// Círculo vermelho piscando na borda, cada vez mais rápido
	// Desenhado por cima da câmera: se o lugar está fora da tela, aparece na borda daquele lado
	showAlert() {
		const left = this.timer / 60, time = this.hasBoss ? ALERT_TIME * 2 : ALERT_TIME;
		if (this.done || left > time) return;
		const x = clamp(this.x - camera.x, 26, view.w - 26);
		const y = clamp(this.y - camera.y, x > view.w - 230 ? 80 : 26, view.h - 26);	// Sem cobrir as skills
		const t = 1 - left / time;
		const on = Math.floor(left * (left < 0.6 ? 12 : 6)) % 2 === 0;
		ctx.fillStyle = on ? 'rgba(255,0,0,.75)' : 'rgba(110,0,0,.35)';
		ctx.beginPath();
		ctx.arc(x, y, 20, 0, Math.PI * 2);
		ctx.fill();
		ctx.strokeStyle = on ? '#ff1010' : 'rgba(150,0,0,.7)';
		ctx.lineWidth = 3;
		ctx.beginPath();
		ctx.arc(x, y, 20 + 22 * (1 - t), 0, Math.PI * 2);
		ctx.stroke();
		drawSprite(img.alert, this.hasBoss ? 1 : 0, x, y);
	}
}

// Reforços de chefe. Com dono, nascem em volta dele; sem dono, numa borda sorteada
function addMinionSpawn(owner, period, minions) {
	const side = () => SIDES[Object.keys(SIDES)[Math.floor(random(0, 4))]]();
	const s = new SpawnPoint(...(owner ? [owner.x, owner.y] : side()), period, Infinity, minions);
	if (!owner) s.next = side;
	spawnPoints.push(s);
	return s;
}
