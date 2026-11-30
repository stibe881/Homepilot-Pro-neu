import * as ImagePicker from 'expo-image-picker';
import { Platform } from 'react-native';

import { HubClient } from '../../api/client';

/**
 * Ein Bild oder Video vom Gerät zum Hub bringen (Punkt 749).
 *
 * Der zweite Weg neben «von einer Adresse laden» - und der einzige, wenn
 * eine Seite ihre Dateien nur an angemeldete Browser herausgibt: Dann lädt
 * man das Video am Telefon oder Rechner herunter und schiebt es von dort
 * zum Hub. Gebraucht vom Baukasten und von «Echte Aufnahme»; vorher stand
 * das nur im Baukasten.
 */
async function dateiWaehlen(): Promise<{ blob: Blob; name: string } | null> {
  if (Platform.OS === 'web') {
    // Im Browser fragt ein Dateifeld - es muss nicht im Baum hängen.
    return new Promise((fertig) => {
      const feld = document.createElement('input');
      feld.type = 'file';
      feld.accept = 'image/jpeg,image/png,image/webp,video/mp4,video/webm,video/quicktime';
      feld.onchange = () => {
        const datei = feld.files?.[0];
        fertig(datei ? { blob: datei, name: datei.name } : null);
      };
      feld.click();
    });
  }
  const erlaubnis = await ImagePicker.requestMediaLibraryPermissionsAsync();
  if (!erlaubnis.granted) {
    throw new Error('Ohne Zugriff auf die Fotos geht das nicht – in den Einstellungen des Telefons freigeben.');
  }
  const ergebnis = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images', 'videos'], quality: 0.9 });
  if (ergebnis.canceled || !ergebnis.assets?.length) return null;
  const bild = ergebnis.assets[0];
  const antwort = await fetch(bild.uri);
  return { blob: await antwort.blob(), name: bild.fileName ?? (bild.type === 'video' ? 'video.mp4' : 'bild.jpg') };
}

/** Wählen lassen und hochladen. `null`: Die Person hat abgebrochen. */
export async function mediumHochladen(client: HubClient): Promise<{ datei: string; video: boolean } | null> {
  const datei = await dateiWaehlen();
  if (!datei) return null;
  return client.roh<{ datei: string; video: boolean }>(
    `/api/beamer/medien?name=${encodeURIComponent(datei.name)}`,
    datei.blob,
    { still: true, timeout: 300_000 }
  );
}
