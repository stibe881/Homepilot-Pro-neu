// react-test-renderer liefert keine eigenen Typen mehr, und @types dazu
// ist nicht installiert. Hier steht der Ausschnitt, den die Tests
// wirklich benutzen: anlegen, neu zeichnen, den Baum durchsuchen,
// abräumen. Was dazukommt, trägt man hier nach - eine vollständige
// Nachbildung wäre Pflege für Dinge, die niemand aufruft.
declare module 'react-test-renderer' {
  import type { ReactElement } from 'react';

  /** Ein Knoten im gezeichneten Baum - mehr als die Eigenschaften
   *  braucht bisher niemand. */
  export interface TestKnoten {
    props: Record<string, unknown>;
    /** Unterhalb dieses Knotens weitersuchen - für «der Chip, in dem
     *  dieses Wort steht». */
    findAll(treffer: (knoten: TestKnoten) => boolean): TestKnoten[];
    /** Unterhalb dieses Knotens nach dem Bauteiltyp suchen - für «die
     *  Texte, die in diesem Knopf stehen» (screens/SettingsScreen.test.tsx):
     *  Ein Knopf ohne Beschriftung als Eigenschaft ist nur an seinem
     *  Text zu erkennen. */
    findAllByType(typ: unknown): TestKnoten[];
  }

  export interface ReactTestRenderer {
    unmount(): void;
    toJSON(): unknown;
    /** Denselben Baum mit anderem Inhalt neu zeichnen. */
    update(element: ReactElement): void;
    root: {
      findAllByType(typ: unknown): TestKnoten[];
      /** Nach einer Eigenschaft statt nach dem Bauteiltyp suchen - für
       *  Knöpfe, die man an ihrer Beschriftung erkennt und nicht an
       *  ihrer Klasse. */
      findAll(treffer: (knoten: TestKnoten) => boolean): TestKnoten[];
    };
  }

  export function act(callback: () => void | Promise<void>): void;

  /** Was `create` sonst noch annimmt - bisher nur, womit eine Referenz auf
   *  ein Bauteil des Browsers gefüllt wird (`ref` an einem `iframe`):
   *  ohne das ist sie im Test leer (screens/Haus3dScreen.web.test.tsx). */
  export interface TestOptionen {
    createNodeMock?: (element: { type: string }) => unknown;
  }

  function create(element: ReactElement, optionen?: TestOptionen): ReactTestRenderer;

  const renderer: { create: typeof create; act: typeof act };
  export { create };
  export type { ReactTestRenderer as ReactTestRendererType };
  export default renderer;
}
