import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { App } from './app';

describe('App', () => {
  let app: App;
  let http: HttpTestingController;

  const scaleReply = {
    root: 'E', scale: 'phrygian', label: 'Frigio', notes: ['E', 'F', 'G', 'A', 'B', 'C', 'D'],
    degrees: ['1', 'b2', 'b3', '4', '5', 'b6', 'b7'], intervals: [0, 1, 3, 5, 7, 8, 10], formula: '',
    steps: ['S', 'T', 'T', 'T', 'S', 'T', 'T'], characteristic: ['b2'], mood: 'Oscuro', brightness: 2, key: 'La b2'
  };

  // Responde todas las peticiones pendientes, incluidas las que se disparan al responder otras.
  const flushAll = () => {
    for (let i = 0; i < 5; i++) {
      const pending = http.match(() => true);
      if (!pending.length) return;
      pending.forEach(r => r.flush(
        r.request.url.endsWith('/theory/scale') ? scaleReply : r.request.url.endsWith('/theory') ? { lessons: [], scales: [] } : []));
    }
  };

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({ imports: [App], providers: [provideHttpClient(), provideHttpClientTesting()] });
    http = TestBed.inject(HttpTestingController);
    app = TestBed.createComponent(App).componentInstance;
    http.match(() => true).forEach(r => r.flush([]));
  });

  afterEach(() => http.verify());

  const idea = (id: string, bars: number) => ({ id, name: id, key: 'E phrygian', tempo: 160, bars, full: false });

  it('arma la canción sumando secciones en orden y cuenta los compases', () => {
    app.ideas.set([idea('a', 4), idea('b', 8)]);
    app.addPart(app.ideas()[0]);
    app.addPart(app.ideas()[1]);
    expect(app.parts().map(p => p.section)).toEqual(['Intro', 'Verso']);
    app.changeRepeats(1, 2);
    expect(app.totalBars).toBe(4 + 8 * 3);
    app.changeRepeats(0, -5);
    expect(app.parts()[0].repeats).toBe(1);
  });

  it('reordena y quita partes', () => {
    app.ideas.set([idea('a', 4), idea('b', 4)]);
    app.addPart(app.ideas()[0]);
    app.addPart(app.ideas()[1]);
    app.movePart(0, 1);
    expect(app.parts().map(p => p.idea_id)).toEqual(['b', 'a']);
    app.removePart(0);
    expect(app.parts().length).toBe(1);
  });

  describe('render', () => {
    const tabs = ['home', 'library', 'generate', 'solos', 'arranger', 'theory'] as const;

    for (const t of tabs) {
      it(`pestaña ${t} se dibuja sin errores`, () => {
        const fixture = TestBed.createComponent(App);
        fixture.componentInstance.go(t);
        fixture.detectChanges();
        flushAll();
        fixture.detectChanges();
        expect(fixture.nativeElement.querySelector('main')).not.toBeNull();
      });
    }

    it('muestra mástil, ficha y acciones del resultado', () => {
      const fixture = TestBed.createComponent(App);
      const c = fixture.componentInstance;
      c.go('theory');
      fixture.detectChanges();
      flushAll();
      fixture.detectChanges();
      const el: HTMLElement = fixture.nativeElement;
      expect(el.querySelectorAll('svg.board .bn').length).toBeGreaterThan(30);
      expect(el.querySelector('.deg.char')).not.toBeNull();

      c.result.set({ tempo: 160, key: 'E phrygian', tuning: [64, 59, 55, 50, 45, 40], structure: 'A', measures: [], tab: '', scale_bars: [] } as any);
      c.go('generate');
      fixture.detectChanges();
      flushAll();
      fixture.detectChanges();
      expect(el.querySelector('.ready')).not.toBeNull();
      expect(el.textContent).toContain('Guardar en mis ideas');
    });
  });

  describe('mástil', () => {
    const phrygian = {
      root: 'E', scale: 'phrygian', label: 'Frigio', notes: [], degrees: ['1', 'b2', 'b3', '4', '5', 'b6', 'b7'],
      intervals: [0, 1, 3, 5, 7, 8, 10], formula: '', steps: [], characteristic: ['b2']
    };

    it('marca la tónica y el grado característico', () => {
      app.scaleInfo.set(phrygian);
      app.buildBoard();
      const notes = app.board()!.notes;
      expect(notes.filter(n => n.kind === 'root').every(n => n.label === '1')).toBeTrue();
      expect(notes.filter(n => n.kind === 'root').length).toBe(9);
      expect(notes.some(n => n.kind === 'char' && n.label === 'b2')).toBeTrue();
      expect(notes.every(n => !n.dim)).toBeTrue();
    });

    it('atenúa las notas fuera de la zona elegida y muestra nombres de nota', () => {
      app.scaleInfo.set(phrygian);
      app.boardZone = 'z1';
      app.boardShow = 'notes';
      app.buildBoard();
      const b = app.board()!;
      expect(b.zone).not.toBeNull();
      expect(b.notes.some(n => n.dim)).toBeTrue();
      expect(b.notes.find(n => n.kind === 'root')!.label).toBe('E');
    });
  });
});
