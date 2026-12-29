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
	campo: { ground: 'campo', wall: 'ruinas', pillar: 'coluna', low: 'entulho', floor: 'laje', trees: [0, 1, 3] },
	jardim: { ground: 'jardim', wall: 'sebe', pillar: 'arvore', low: 'moita', floor: 'canteiro', trees: [0, 1, 2, 3] },
	// Guardado para os próximos níveis: ainda não tem área usando
	interior: { ground: 'patio', wall: 'ruinas', pillar: 'coluna', low: 'entulho', floor: 'laje', trees: [0] },
};
const themeImages = t => [t.ground, t.wall, t.pillar, t.low, t.floor, 'arvore', 'moita', 'tombada', 'altar', 'fonte', 'calcada'];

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

	// A água mexe, então a fonte é desenhada a cada quadro
	showFountain() {
		if (this.fountain) drawSprite(img.fonte, Math.floor(ticks / 10) % 4, W / 2, H / 2);
	}

	// O cenário não muda durante a partida: desenha uma vez só, numa imagem guardada
	draw() {
		const { theme } = this;
		const image = document.createElement('canvas');
		image.width = W;
		image.height = H;
		const g = image.getContext('2d');
		g.fillStyle = g.createPattern(img[theme.ground], 'repeat');
		g.fillRect(0, 0, W, H);
		const each = f => {
			for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) f(this.at(c, r), c, r, (c * 7 + r * 13 + c * r) % 4);
		};
		// Tiras de desenhos quadrados, um ao lado do outro. (c, r) é o bloco e up quanto o desenho sobe
		const piece = (name, v, c, r, up = 0) => {
			const p = img[name], size = p.height;
			g.drawImage(p, v * size, 0, size, size, Math.round((c + 0.5) * TILE - size / 2), Math.round((r + 0.5) * TILE - size / 2 - up), size, size);
		};
		const isTree = t => t === 'T' || (t === 'o' && theme.pillar === 'arvore');
		const pair = (c, r) => theme.low === 'entulho' && this.at(c, r) === '~' && this.at(c + 1, r) === '~';

		if (this.altar) g.drawImage(img.altar, (W - img.altar.width) / 2, (H - img.altar.height) / 2);
		if (this.fountain) g.drawImage(img.calcada, (W - img.calcada.width) / 2, (H - img.calcada.height) / 2);
		each((t, c, r, v) => {
			if (t !== ',') return;
			const onAltar = this.altar && Math.hypot((c + 0.5) * TILE - W / 2, (r + 0.5) * TILE - H / 2) < 155;
			if (!onAltar) piece(theme.floor, v, c, r);
		});

		g.fillStyle = 'rgba(12,30,30,.3)';
		g.beginPath();
		each((t, c, r) => {
			const x = c * TILE, y = r * TILE;
			if (t === '#') g.rect(x + 5, y + 7, TILE, TILE);
			else if (isTree(t)) g.roundRect(x - 5, y - 1, 38, 36, 18);
			else if (t === 'o') g.roundRect(x, y + 4, TILE + 10, TILE + 7, 10);
			else if (t !== 'f' && LOW.includes(t)) g.roundRect(x + 3, y + 4, TILE - 2, TILE - 2, 7);
		});
		if (this.fountain) g.arc(W / 2 + 4, H / 2 + 8, 62, 0, Math.PI * 2);
		g.fill();

		each((t, c, r, v) => {
			if (t === '#') {
				const w = (dc, dr) => this.at(c + dc, r + dr) === '#';
				const mask = w(0, -1) + w(1, 0) * 2 + w(0, 1) * 4 + w(-1, 0) * 8;
				g.drawImage(img[theme.wall], mask * TILE, v * TILE, TILE, TILE, c * TILE, r * TILE, TILE, TILE);
			}
			else if (t === 'b') piece('moita', v, c, r, 1);
			else if (pair(c, r)) g.drawImage(img.tombada, c * TILE - 2, r * TILE - 2);
			else if (t === '~' && !pair(c - 1, r)) piece(theme.low, v, c, r, theme.low === 'moita' ? 1 : 0);
		});
		// Copas e colunas por último: são maiores que o bloco
		each((t, c, r, v) => {
			if (isTree(t)) piece('arvore', theme.trees[(c + r * 3) % theme.trees.length], c, r, 3);
			else if (t === 'o') piece(theme.pillar, v, c, r, 2);
		});
		return image;
	}
}
