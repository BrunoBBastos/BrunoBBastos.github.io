/*
	O cenário é uma grade de 52x34 blocos de 20x20 (os desenhos estão em Level.js):
	  #  parede: ninguém passa e segura flecha
	  o  coluna: igual à parede
	  T  árvore: igual à parede
	  ~  entulho: ninguém passa, mas a flecha voa por cima (dois seguidos = coluna tombada)
	  b  moita: igual ao entulho
	  f  fonte: igual ao entulho (6x6 blocos, desenhada inteira pelo level com fountain: true)
	  ,  só enfeite
	O tema da área decide a aparência: no Jardim a parede é cerca viva e a coluna é árvore.
*/
const TALL = '#oT', LOW = '~bf';
const THEMES = {
	campo: { ground: 'campo', wall: 'ruinas', pillar: 'coluna', low: 'entulho', floor: 'laje', trees: [0, 1, 2],
		dust: '#cfe0a0', chips: ['#b3b7aa', '#848f92', '#dfddc6'], air: { amount: 34, color: ['#fff6d0', '#ffffff', '#e8f5b0'], glow: '255,240,170' } },
	jardim: { ground: 'jardim', wall: 'sebe', pillar: 'arvore', low: 'moita', floor: 'canteiro', trees: [1, 3, 0, 1],
		dust: '#a9d8a4', chips: ['#6bb255', '#b5d86c', '#378a4d'], air: { amount: 40, color: ['#ffc4d2', '#f08fae', '#ffe9f0'] } },
	// Guardado para os próximos níveis: ainda não tem área usando
	interior: { ground: 'patio', wall: 'ruinas', pillar: 'coluna', low: 'entulho', floor: 'laje', trees: [0],
		dust: '#b8b4c8', chips: ['#b3b7aa', '#848f92', '#dfddc6'], air: { amount: 20, color: ['#e8e4d0'] } },
};
const themeImages = t => [t.ground, t.wall, t.pillar, t.low, t.floor, 'arvore', 'moita', 'tombada', 'altar', 'fonte', 'chafariz', 'calcada'];

const WALL_UP = 30;			// Quanto o desenho da parede sobe acima do bloco
const TILE = 20, COLS = 52, ROWS = 34;
const W = COLS * TILE, H = ROWS * TILE;		// Tamanho do mundo: sempre o mesmo, a câmera é que se adapta
const WALL_RADIUS = 9;		// Folga dos personagens com a parede (cabe num vão de um bloco)
const WIDE = 15;			// Meia largura a partir da qual vale o caminho de quem é largo (o cavaleiro)
const FAR = 1e9;
const NEIGHBORS = [[1, 0, 10], [-1, 0, 10], [0, 1, 10], [0, -1, 10], [1, 1, 14], [1, -1, 14], [-1, 1, 14], [-1, -1, 14]];

class GameMap {
	constructor(level, theme) {
		this.rows = level.map;
		this.theme = theme;
		this.altar = level.altar;	// Tablado de pedra no meio, só visual
		this.fountain = level.fountain;
		this.solid = new Uint8Array(COLS * ROWS);	// Bloqueia quem anda
		this.tall = new Uint8Array(COLS * ROWS);	// Bloqueia flecha
		this.cost = new Int32Array(COLS * ROWS);	// Distância de cada bloco até o player
		this.wideCost = new Int32Array(COLS * ROWS);	// A mesma distância, para quem é largo
		this.tight = new Uint8Array(COLS * ROWS);	// Blocos em que alguém largo ficaria espremido
		this.target = -1;
		for (let r = 0; r < ROWS; r++) {
			for (let c = 0; c < COLS; c++) {
				const t = this.at(c, r);
				this.solid[r * COLS + c] = (TALL + LOW).includes(t);
				this.tall[r * COLS + c] = TALL.includes(t);
			}
		}
		for (let k = 0; k < this.tight.length; k++) this.tight[k] = this.push(this.center(k), WIDE);
		this.image = this.draw();
	}

	at(c, r) {
		return this.rows[r]?.[c] || '.';
	}

	cell(x, y) {
		return clamp(Math.floor(y / TILE), 0, ROWS - 1) * COLS + clamp(Math.floor(x / TILE), 0, COLS - 1);
	}

	center(k) {
		const c = k % COLS;
		return { x: (c + 0.5) * TILE, y: ((k - c) / COLS + 0.5) * TILE };
	}

	stopsArrow(x, y) {
		return x >= 0 && x < W && y >= 0 && y < H && this.tall[this.cell(x, y)] === 1;
	}

	// Empurra para fora da parede quem encostar. Devolve true se encostou
	push(s, r = WALL_RADIUS) {
		let touched = false;
		const c0 = Math.floor((s.x - r) / TILE), c1 = Math.floor((s.x + r) / TILE);
		const r0 = Math.floor((s.y - r) / TILE), r1 = Math.floor((s.y + r) / TILE);
		for (let row = Math.max(r0, 0); row <= Math.min(r1, ROWS - 1); row++) {
			for (let col = Math.max(c0, 0); col <= Math.min(c1, COLS - 1); col++) {
				if (!this.solid[row * COLS + col]) continue;
				const left = col * TILE, top = row * TILE;
				const dx = s.x - clamp(s.x, left, left + TILE), dy = s.y - clamp(s.y, top, top + TILE);
				const d = Math.hypot(dx, dy);
				if (d >= r) continue;
				touched = true;
				if (d > 0) {
					s.x += dx / d * (r - d);
					s.y += dy / d * (r - d);
				}
				else { // Entrou inteiro no bloco: sai pelo lado mais perto
					const outs = [[s.x - left, -1, 0], [left + TILE - s.x, 1, 0], [s.y - top, 0, -1], [top + TILE - s.y, 0, 1]];
					const [depth, ox, oy] = outs.sort((a, b) => a[0] - b[0])[0];
					s.x += ox * (depth + r);
					s.y += oy * (depth + r);
				}
			}
		}
		return touched;
	}

	// O caminho reto de a até b está livre? (r = metade da largura de quem passa)
	clear(a, b, grid = this.solid, r = WALL_RADIUS - 1) {
		const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1;
		const sx = -dy / d * r, sy = dx / d * r;
		for (let i = 0; i <= d; i += 6) {
			const x = a.x + dx * i / d, y = a.y + dy * i / d;
			if (grid[this.cell(x + sx, y + sy)] || grid[this.cell(x - sx, y - sy)]) return false;
		}
		return true;
	}

	// Espalha a distância a partir do player. Todos os inimigos usam o mesmo resultado,
	// e só recalcula quando o player muda de bloco
	updatePaths(p) {
		const start = this.cell(p.x, p.y);
		if (start === this.target) return;
		this.target = start;
		this.spread(this.cost, start);
		// Bloco apertado custa caro em vez de ser proibido: ele só entra se não houver outro jeito
		this.spread(this.wideCost, start, k => this.tight[k] ? 150 : 0);
	}

	spread(cost, start, extra = () => 0) {
		cost.fill(FAR);
		cost[start] = 0;
		const queue = [start];
		for (let i = 0; i < queue.length; i++) {
			const at = queue[i];
			this.eachNeighbor(at, (next, step) => {
				const c = cost[at] + step + extra(next);
				if (c < cost[next]) {
					cost[next] = c;
					queue.push(next);
				}
			});
		}
	}

	eachNeighbor(at, visit) {
		const c = at % COLS, r = (at - c) / COLS;
		for (const [dc, dr, step] of NEIGHBORS) {
			const nc = c + dc, nr = r + dr;
			if (nc < 0 || nr < 0 || nc >= COLS || nr >= ROWS || this.solid[nr * COLS + nc]) continue;
			// Não corta quina na diagonal
			if (dc && dr && (this.solid[r * COLS + nc] || this.solid[nr * COLS + c])) continue;
			visit(nr * COLS + nc, step);
		}
	}

	// Quanto dá para andar em linha reta nessa direção até a lateral ou a frente pegar numa parede
	freeRun(from, angle, r, max = 900) {
		const c = Math.cos(angle), s = Math.sin(angle);
		for (let d = 0; d < max; d += 6) {
			const x = from.x + c * d, y = from.y + s * d;
			if (this.solid[this.cell(x - s * r, y + c * r)] || this.solid[this.cell(x + s * r, y - c * r)] || this.solid[this.cell(x, y)]) return d;
		}
		return max;
	}

	// Aversão a parede: vetor de 0 a 1 para longe dos blocos a menos de r
	awayFromWalls(p, r) {
		let x = 0, y = 0;
		const c0 = Math.max(Math.floor((p.x - r) / TILE), 0), c1 = Math.min(Math.floor((p.x + r) / TILE), COLS - 1);
		const r0 = Math.max(Math.floor((p.y - r) / TILE), 0), r1 = Math.min(Math.floor((p.y + r) / TILE), ROWS - 1);
		for (let row = r0; row <= r1; row++) {
			for (let col = c0; col <= c1; col++) {
				if (!this.solid[row * COLS + col]) continue;
				const dx = p.x - clamp(p.x, col * TILE, (col + 1) * TILE), dy = p.y - clamp(p.y, row * TILE, (row + 1) * TILE);
				const d = Math.hypot(dx, dy);
				if (d === 0 || d >= r) continue;
				x += dx / d * (1 - d / r);
				y += dy / d * (1 - d / r);
			}
		}
		const size = Math.max(Math.hypot(x, y), 1);
		return { x: x / size, y: y / size };
	}

	// Para onde ir agora se quer chegar no player. r = metade da largura de quem anda
	wayTo(from, target, r = WALL_RADIUS - 1) {
		if (this.clear(from, target, this.solid, r)) return target;
		const cost = r >= WIDE - 1 ? this.wideCost : this.cost;
		const step = at => {
			let best = at;
			this.eachNeighbor(at, next => {
				if (cost[next] < cost[best]) best = next;
			});
			return best;
		};
		let at = step(this.cell(from.x, from.y)), goal = this.center(at);
		if (r < WIDE - 1) return goal;
		// Quem é largo mira o ponto mais longe do caminho que já enxerga, em vez de ir de bloco em bloco
		for (let i = 0; i < 14; i++) {
			at = step(at);
			const far = this.center(at);
			if (!this.clear(from, far, this.solid, r)) break;
			goal = far;
		}
		return goal;
	}

	// O ponto livre mais próximo de p em que cabe alguém com r de meia largura
	roomFor(p, r) {
		const q = { x: p.x, y: p.y };
		this.push(q, r);
		return q;
	}

	touchesWall(x, y, r) {
		return this.push({ x, y }, r);
	}

	reachable(x, y) {
		return this.cost[this.cell(x, y)] < FAR;
	}

	// A água mexe, então a bacia da fonte é desenhada a cada quadro. O chafariz do meio entra em objects
	showFountain() {
		if (this.fountain) ctx.drawImage(img.fonte, Math.floor(ticks / 7) % 8 * 140, 0, 140, 140, W / 2 - 70, H / 2 - 74, 140, 140);
	}

	// O cenário não muda durante a partida. O que é chão (com as sombras) vira uma imagem só;
	// o que tem altura vai para objects, porque pode ficar na frente ou atrás dos personagens
	draw() {
		const { theme } = this;
		const image = newCanvas(W, H), g = image.getContext('2d');
		const each = f => {
			for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) f(this.at(c, r), c, r, (c * 7 + r * 13 + c * r) % 4);
		};
		const isTree = t => t === 'T' || (t === 'o' && theme.pillar === 'arvore');
		const pair = (c, r) => theme.low === 'entulho' && this.at(c, r) === '~' && this.at(c + 1, r) === '~';

		g.save();
		if (LEVELS.findIndex(l => l.map === this.rows) % 2) { // Metade dos levels usa o gramado espelhado
			g.translate(W, 0);
			g.scale(-1, 1);
		}
		g.fillStyle = g.createPattern(img[theme.ground], 'repeat');
		g.fillRect(0, 0, W, H);
		g.restore();
		if (this.altar) g.drawImage(img.altar, W / 2 - 165, H / 2 - 165);
		if (this.fountain) g.drawImage(img.calcada, W / 2 - 100, H / 2 - 100);
		each((t, c, r, v) => {
			if (t !== ',') return;
			const onAltar = this.altar && Math.hypot((c + 0.5) * TILE - W / 2, (r + 0.5) * TILE - H / 2) < 170;
			if (!onAltar) g.drawImage(img[theme.floor], v * 30, 0, 30, 30, c * TILE - 5, r * TILE - 5, 30, 30);
		});

		// Sombras projetadas para baixo e para a direita, todas juntas para não escurecer onde se cruzam
		const shadows = newCanvas(W, H), s = shadows.getContext('2d');
		s.fillStyle = '#0e223a';
		const slide = (x, y, w, h, dx, dy) => { // Retângulo arrastado na direção da sombra
			for (let i = 0; i <= 8; i++) s.fillRect(x + dx * i / 8, y + dy * i / 8, w, h);
		};
		each((t, c, r) => {
			const x = c * TILE, y = r * TILE;
			if (t === '#') slide(x, y, TILE, TILE, 13, 8);
			else if (isTree(t)) {
				slide(x + 6, y + 8, 7, 6, 14, 9);
				s.beginPath();
				s.ellipse(x + 30, y + 20, 27, 17, 0.2, 0, Math.PI * 2);
				s.fill();
			}
			else if (t === 'o') slide(x + 2, y + 3, 16, 14, 20, 12);
			else if (t !== 'f' && LOW.includes(t)) {
				s.beginPath();
				s.ellipse(x + 14, y + 14, 12, 8, 0, 0, Math.PI * 2);
				s.fill();
			}
		});
		if (this.fountain) {
			s.beginPath();
			s.arc(W / 2 + 6, H / 2 + 6, 60, 0, Math.PI * 2);
			s.fill();
		}
		g.globalAlpha = 0.36;
		g.drawImage(shadows, 0, 0);

		// key: linha do chão usada na ordem de profundidade
		this.objects = [];
		const add = (image, sx, w, h, x, y, key, more) => this.objects.push({ image, sx, w, h, x, y, key, cx: x + w / 2, alpha: 1, ...more });
		for (let r = 0; r < ROWS; r++) { // Paredes: cada trecho seguido na linha vira uma peça só, sem emenda
			for (let c = 0; c < COLS; c++) {
				if (this.at(c, r) !== '#') continue;
				let end = c;
				while (this.at(end, r) === '#') end++;
				const h = TILE + WALL_UP, strip = newCanvas((end - c) * TILE, h), p = strip.getContext('2d');
				for (let i = c; i < end; i++) {
					const w = (dc, dr) => this.at(i + dc, r + dr) === '#';
					const mask = w(0, -1) + w(1, 0) * 2 + w(0, 1) * 4 + w(-1, 0) * 8;
					const v = theme.wall === 'sebe' ? i % 4 + r % 4 * 4 : (i * 7 + r * 5 + i * r) % 4;
					p.drawImage(img[theme.wall], mask * TILE, v * h, TILE, h, (i - c) * TILE, 0, TILE, h);
				}
				add(strip, 0, strip.width, h, c * TILE, r * TILE - WALL_UP, (r + 0.5) * TILE);
				c = end;
			}
		}
		each((t, c, r, v) => {
			const x = (c + 0.5) * TILE, y = (r + 0.5) * TILE;
			if (isTree(t)) add(img.arvore, theme.trees[(c + r * 3) % theme.trees.length] * 84, 84, 112, x - 42, y - 82, y, { cover: { w: 30, h: 74 } });
			else if (t === 'o') add(img.coluna, v * 48, 48, 76, x - 24, y - 58, y, { cover: { w: 16, h: 56 } });
			else if (t === 'b' || (t === '~' && theme.low === 'moita')) add(img.moita, v * 40, 40, 40, x - 20, y - 26, y);
			else if (pair(c, r)) add(img.tombada, 0, 56, 40, x + 10 - 28, y - 24, y);
			else if (t === '~' && !pair(c - 1, r)) add(img.entulho, v * 36, 36, 36, x - 18, y - 22, y);
		});
		if (this.fountain) add(img.chafariz, 0, 72, 84, W / 2 - 36, H / 2 - 60, H / 2 + 6, { frames: 8 });
		return image;
	}
}

function newCanvas(w, h) {
	const c = document.createElement('canvas');
	c.width = w;
	c.height = h;
	return c;
}
