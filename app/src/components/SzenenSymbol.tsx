import { Ionicons, MaterialCommunityIcons } from '@expo/vector-icons';
import type { StyleProp, TextStyle } from 'react-native';

import { szenensymbolLesen } from '../lib/szenensymbol';

/**
 * Das Zeichen einer Szene - aus den Ionicons oder, mit «mdi:» davor, aus
 * den MaterialCommunityIcons (Punkt 769: das Nintendo-Zeichen für
 * «Switch zocken»). Überall, wo ein Szenensymbol gezeichnet wird, steht
 * diese Komponente; sonst zeigte eine Stelle das Zeichen und die nächste
 * ein Fragezeichen.
 */
export function SzenenSymbol({
  icon,
  ersatz,
  size,
  color,
  style,
}: {
  icon: string | null | undefined;
  ersatz?: string;
  size: number;
  color: string;
  style?: StyleProp<TextStyle>;
}) {
  const symbol = szenensymbolLesen(icon, ersatz);
  if (symbol.satz === 'mdi') {
    return (
      <MaterialCommunityIcons
        name={symbol.name as keyof typeof MaterialCommunityIcons.glyphMap}
        size={size}
        color={color}
        style={style}
      />
    );
  }
  return (
    <Ionicons
      name={symbol.name as keyof typeof Ionicons.glyphMap}
      size={size}
      color={color}
      style={style}
    />
  );
}
