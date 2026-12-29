/*
	O cenário é uma grade de 52x34 blocos de 20x20 (os desenhos estão em Level.js):
	  #  parede: ninguém passa e segura flecha
	  o  coluna: igual à parede
	  ~  entulho: ninguém passa, mas a flecha voa por cima
	  ,  laje solta: só enfeite
*/
const TILE = 20, COLS = 52, ROWS = 34;
const W = COLS * TILE, H = ROWS * TILE;		// Tamanho do mundo: sempre o mesmo, a câmera é que se adapta
const WALL_RADIUS = 9;		// Folga dos personagens com a parede (cabe num vão de um bloco)
const FAR = 1e9;
const NEIGHBORS = [[1, 0, 10], [-1, 0, 10], [0, 1, 10], [0, -1, 10], [1, 1, 14], [1, -1, 14], [-1, 1, 14], [-1, -1, 14]];

class GameMap {
	constructor(rows, ground) {
		this.rows = rows;
		this.solid = new Uint8Array(COLS * ROWS);	// Bloqueia quem anda
		this.tall = new Uint8Array(COLS * ROWS);	// Bloqueia flecha
		this.cost = new Int32Array(COLS * ROWS);	// Distância de cada bloco até o player
		this.target = -1;
		for (let r = 0; r < ROWS; r++) {
			for (let c = 0; c < COLS; c++) {
				const t = this.at(c, r);
				this.solid[r * COLS + c] = '#o~'.includes(t);
				this.tall[r * COLS + c] = '#o'.includes(t);
			}
		}
		this.image = this.draw(ground);
	}

	at(c, r) {
		return this.rows[r]?.[c] || '.';
	}

	cell(x, y) {
		return clamp(Math.floor(y / TILE), 0, ROWS - 1) * COLS + clamp(Math.floor(x / TILE), 0, COLS - 1);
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
		this.cost.fill(FAR);
		this.cost[start] = 0;
		const queue = [start];
		for (let i = 0; i < queue.length; i++) {
			const at = queue[i];
			this.eachNeighbor(at, (next, step) => {
				const cost = this.cost[at] + step;
				if (cost < this.cost[next]) {
					this.cost[next] = cost;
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

	// Para onde ir agora se quer chegar no player
	wayTo(from, target) {
		if (this.clear(from, target)) return target;
		const at = this.cell(from.x, from.y);
		let best = at, cost = this.cost[at];
		this.eachNeighbor(at, next => {
			if (this.cost[next] < cost) {
				cost = this.cost[next];
				best = next;
			}
		});
		const c = best % COLS;
		return { x: (c + 0.5) * TILE, y: ((best - c) / COLS + 0.5) * TILE };
	}

	touchesWall(x, y, r) {
		return this.push({ x, y }, r);
	}

	reachable(x, y) {
		return this.cost[this.cell(x, y)] < FAR;
	}

	// Chão e ruínas não mudam durante a partida: desenha uma vez só, numa imagem guardada
	draw(ground) {
		const image = document.createElement('canvas');
		image.width = W;
		image.height = H;
		const g = image.getContext('2d');
		g.fillStyle = g.createPattern(ground, 'repeat');
		g.fillRect(0, 0, W, H);
		const each = f => {
			for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) f(this.at(c, r), c, r, (c * 7 + r * 13 + c * r) % 4);
		};
		const tile = (sc, sr, c, r) => g.drawImage(img.ruinas, sc * TILE, sr * TILE, TILE, TILE, c * TILE, r * TILE, TILE, TILE);
		each((t, c, r, v) => t === ',' && tile(4 + v, 4, c, r));

		g.fillStyle = 'rgba(16,30,34,.3)';
		g.beginPath();
		each((t, c, r) => {
			if (t === '#') g.rect(c * TILE + 5, r * TILE + 7, TILE, TILE);
			if (t === 'o') g.roundRect(c * TILE, r * TILE + 4, TILE + 10, TILE + 7, 10);
			if (t === '~') g.roundRect(c * TILE + 3, r * TILE + 4, TILE - 2, TILE - 2, 7);
		});
		g.fill();

		each((t, c, r, v) => {
			if (t === '~') tile(v, 4, c, r);
			if (t === '#') {
				const w = (dc, dr) => this.at(c + dc, r + dr) === '#';
				tile(w(0, -1) + w(1, 0) * 2 + w(0, 1) * 4 + w(-1, 0) * 8, v, c, r);
			}
		});
		each((t, c, r, v) => t === 'o' && g.drawImage(img.coluna, v * 32, 0, 32, 32, c * TILE - 6, r * TILE - 8, 32, 32));
		return image;
	}
}
