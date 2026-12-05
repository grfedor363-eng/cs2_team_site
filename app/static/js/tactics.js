function cssVar(name, fallback) {
  try {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;
  } catch (error) {
    return fallback;
  }
}

class TacticCanvas {
  constructor(canvas, options = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.shapes = Array.isArray(options.shapes) ? options.shapes.slice() : [];
    this.readonly = Boolean(options.readonly);
    this.tool = 'arrow';
    this.defaultColor = cssVar('--accent', '#ff6b35');
    this.color = options.color || this.defaultColor;
    this.width = 5;
    this.undoStack = [];
    this.redoStack = [];
    this.draft = null;
    this.start = null;
    this.bg = null;

    if (options.background) {
      const image = new Image();
      image.onload = () => { this.bg = image; this.render(); };
      image.src = options.background;
    }

    if (!this.readonly) this.bindEvents();
    TacticCanvas.instances.push(this);
    this.render();
  }

  setTool(tool) { this.tool = tool; }
  setColor(color) { this.color = color; }
  setWidth(width) { this.width = width; }
  export() { return this.shapes.map(shape => Object.assign({}, shape)); }

  point(event) {
    const rect = this.canvas.getBoundingClientRect();
    return {
      x: (event.clientX - rect.left) * this.canvas.width / rect.width,
      y: (event.clientY - rect.top) * this.canvas.height / rect.height
    };
  }

  bindEvents() {
    this.canvas.addEventListener('pointerdown', event => {
      event.preventDefault();
      this.canvas.setPointerCapture(event.pointerId);
      const point = this.point(event);

      if (this.tool === 'eraser') {
        this.pushUndo();
        this.shapes = this.shapes.filter(shape => !this.hit(shape, point));
        this.render();
        return;
      }
      if (this.tool === 'text') {
        const text = window.prompt('Введите подпись:');
        if (text) {
          this.pushUndo();
          this.shapes.push({
            type: 'text', x1: point.x, y1: point.y,
            text: text.slice(0, 60), size: 38,
            color: this.color, width: this.width
          });
          this.render();
        }
        return;
      }

      this.start = point;
      this.draft = this.makeShape(point, point);
      this.render();
    });

    this.canvas.addEventListener('pointermove', event => {
      if (!this.start) return;
      this.draft = this.makeShape(this.start, this.point(event));
      this.render();
    });

    const finish = () => {
      if (this.start && this.draft) {
        const small = Math.abs(this.draft.x2 - this.draft.x1) < 4 &&
                      Math.abs(this.draft.y2 - this.draft.y1) < 4;
        if (!small) {
          this.pushUndo();
          this.shapes.push(this.draft);
        }
      }
      this.start = null;
      this.draft = null;
      this.render();
    };
    this.canvas.addEventListener('pointerup', finish);
    this.canvas.addEventListener('pointercancel', finish);
  }

  makeShape(a, b) {
    const base = { color: this.color, width: this.width };
    if (this.tool === 'line') return Object.assign(base, {type: 'line', x1: a.x, y1: a.y, x2: b.x, y2: b.y});
    if (this.tool === 'rect') return Object.assign(base, {type: 'rect', x1: a.x, y1: a.y, x2: b.x, y2: b.y});
    if (this.tool === 'circle') {
      const r = Math.max(6, Math.hypot(b.x - a.x, b.y - a.y));
      return Object.assign(base, {type: 'circle', x1: a.x, y1: a.y, r: r});
    }
    if (this.tool === 'smoke' || this.tool === 'flash' || this.tool === 'he') {
      const r = Math.max(18, Math.hypot(b.x - a.x, b.y - a.y));
      return Object.assign(base, {type: this.tool, x1: a.x, y1: a.y, r: r});
    }
    return Object.assign(base, {type: 'arrow', x1: a.x, y1: a.y, x2: b.x, y2: b.y});
  }

  pushUndo() {
    this.undoStack.push(JSON.stringify(this.shapes));
    if (this.undoStack.length > 50) this.undoStack.shift();
    this.redoStack = [];
  }

  undo() {
    if (!this.undoStack.length) return;
    this.redoStack.push(JSON.stringify(this.shapes));
    this.shapes = JSON.parse(this.undoStack.pop());
    this.render();
  }

  redo() {
    if (!this.redoStack.length) return;
    this.undoStack.push(JSON.stringify(this.shapes));
    this.shapes = JSON.parse(this.redoStack.pop());
    this.render();
  }

  clear() {
    this.pushUndo();
    this.shapes = [];
    this.render();
  }

  hit(shape, point) {
    const dx = point.x - shape.x1;
    const dy = point.y - shape.y1;
    if (shape.type === 'circle' || shape.type === 'smoke' || shape.type === 'flash' || shape.type === 'he') {
      return Math.hypot(dx, dy) <= (shape.r || 20);
    }
    if (shape.type === 'rect') {
      return point.x >= Math.min(shape.x1, shape.x2) && point.x <= Math.max(shape.x1, shape.x2) &&
             point.y >= Math.min(shape.y1, shape.y2) && point.y <= Math.max(shape.y1, shape.y2);
    }
    if (shape.type === 'text') {
      return Math.abs(dx) < 140 && Math.abs(dy) < 40;
    }
    const vx = shape.x2 - shape.x1;
    const vy = shape.y2 - shape.y1;
    const length = vx * vx + vy * vy;
    if (!length) return Math.hypot(dx, dy) < 12;
    const t = Math.max(0, Math.min(1, ((point.x - shape.x1) * vx + (point.y - shape.y1) * vy) / length));
    return Math.hypot(point.x - (shape.x1 + t * vx), point.y - (shape.y1 + t * vy)) < Math.max(10, (shape.width || 4) * 2);
  }

  render() {
    const ctx = this.ctx;
    const w = this.canvas.width;
    const h = this.canvas.height;
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = cssVar('--canvas-bg', '#131a24');
    ctx.fillRect(0, 0, w, h);
    if (this.bg) ctx.drawImage(this.bg, 0, 0, w, h);
    for (const shape of this.shapes) this.drawShape(ctx, shape);
    if (this.draft) this.drawShape(ctx, this.draft);
  }

  drawShape(ctx, shape) {
    ctx.save();
    const fallback = this.defaultColor || '#ff6b35';
    ctx.strokeStyle = shape.color || fallback;
    ctx.fillStyle = shape.color || fallback;
    ctx.lineWidth = shape.width || 5;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';

    if (shape.type === 'arrow' || shape.type === 'line') {
      ctx.beginPath();
      ctx.moveTo(shape.x1, shape.y1);
      ctx.lineTo(shape.x2, shape.y2);
      ctx.stroke();
      if (shape.type === 'arrow') {
        const angle = Math.atan2(shape.y2 - shape.y1, shape.x2 - shape.x1);
        const head = 20;
        ctx.beginPath();
        ctx.moveTo(shape.x2, shape.y2);
        ctx.lineTo(shape.x2 - head * Math.cos(angle - .45), shape.y2 - head * Math.sin(angle - .45));
        ctx.moveTo(shape.x2, shape.y2);
        ctx.lineTo(shape.x2 - head * Math.cos(angle + .45), shape.y2 - head * Math.sin(angle + .45));
        ctx.stroke();
      }
    } else if (shape.type === 'rect') {
      ctx.strokeRect(
        Math.min(shape.x1, shape.x2), Math.min(shape.y1, shape.y2),
        Math.abs(shape.x2 - shape.x1), Math.abs(shape.y2 - shape.y1)
      );
    } else if (shape.type === 'circle') {
      ctx.beginPath();
      ctx.arc(shape.x1, shape.y1, shape.r || 10, 0, Math.PI * 2);
      ctx.stroke();
    } else if (shape.type === 'smoke' || shape.type === 'flash' || shape.type === 'he') {
      const fill = shape.type === 'smoke' ? '#9ca3af' : (shape.type === 'flash' ? '#ffffff' : '#f97316');
      ctx.globalAlpha = shape.type === 'flash' ? .85 : .55;
      ctx.beginPath();
      ctx.arc(shape.x1, shape.y1, shape.r || 30, 0, Math.PI * 2);
      ctx.fillStyle = fill;
      ctx.fill();
      ctx.globalAlpha = 1;
      ctx.strokeStyle = fill;
      ctx.stroke();
    } else if (shape.type === 'text') {
      ctx.font = `bold ${shape.size || 36}px Arial, sans-serif`;
      ctx.fillText(String(shape.text || ''), shape.x1, shape.y1);
    }
    ctx.restore();
  }
}

TacticCanvas.instances = [];

document.addEventListener('themechange', function () {
  TacticCanvas.instances.forEach(function (instance) {
    instance.defaultColor = cssVar('--accent', '#ff6b35');
    instance.render();
  });
});

window.TacticCanvas = TacticCanvas;
