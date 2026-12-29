<?php
// Escritor mínimo de .xlsx: valores, combinaciones y color de fondo.
class Hoja
{
    private $celdas = [];
    private $colores = [];
    private $combinadas = [];

    public static function letra($n)
    {
        $s = '';
        while ($n > 0) {
            $s = chr(65 + ($n - 1) % 26) . $s;
            $n = intdiv($n - 1, 26);
        }
        return $s;
    }

    public function valor($col, $fila, $v)
    {
        $this->celdas[$fila][$col] = $v;
    }

    public function color($col, $fila, $rgb)
    {
        $this->colores[$fila][$col] = $rgb;
    }

    public function combinar($rango)
    {
        $this->combinadas[$rango] = true;
    }

    public function enviar()
    {
        $paleta = array_values(array_unique(array_merge([], ...array_map('array_values', $this->colores ?: [[]]))));
        $filas = '';
        $numeros = array_unique(array_merge(array_keys($this->celdas), array_keys($this->colores)));
        sort($numeros);
        foreach ($numeros as $f) {
            $columnas = array_unique(array_merge(array_keys($this->celdas[$f] ?? []), array_keys($this->colores[$f] ?? [])));
            sort($columnas);
            $filas .= "<row r=\"$f\">";
            foreach ($columnas as $k) {
                $estilo = isset($this->colores[$f][$k]) ? array_search($this->colores[$f][$k], $paleta) + 1 : 0;
                $v = $this->celdas[$f][$k] ?? null;
                $ref = self::letra($k) . $f;
                if ($v === null) {
                    $filas .= "<c r=\"$ref\" s=\"$estilo\"/>";
                } elseif (is_int($v) || is_float($v)) {
                    $filas .= "<c r=\"$ref\" s=\"$estilo\"><v>$v</v></c>";
                } else {
                    $filas .= "<c r=\"$ref\" s=\"$estilo\" t=\"inlineStr\"><is><t>" . htmlspecialchars($v, ENT_XML1) . '</t></is></c>';
                }
            }
            $filas .= '</row>';
        }
        $rangos = '';
        foreach (array_keys($this->combinadas) as $r) {
            $rangos .= "<mergeCell ref=\"$r\"/>";
        }
        $rellenos = '<fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>';
        $formatos = '<xf fillId="0"/>';
        foreach ($paleta as $i => $rgb) {
            $rellenos .= "<fill><patternFill patternType=\"solid\"><fgColor rgb=\"FF$rgb\"/></patternFill></fill>";
            $formatos .= '<xf fillId="' . ($i + 2) . '" applyFill="1"/>';
        }
        $x = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' . "\n";
        $m = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main';
        $o = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';
        $p = 'http://schemas.openxmlformats.org/package/2006';
        $t = 'application/vnd.openxmlformats-officedocument.spreadsheetml';
        $ruta = tempnam(sys_get_temp_dir(), 'hoja');
        $zip = new ZipArchive();
        $zip->open($ruta, ZipArchive::OVERWRITE);
        $zip->addFromString('[Content_Types].xml', $x . "<Types xmlns=\"$p/content-types\"><Default Extension=\"rels\" ContentType=\"application/vnd.openxmlformats-package.relationships+xml\"/><Override PartName=\"/xl/workbook.xml\" ContentType=\"$t.sheet.main+xml\"/><Override PartName=\"/xl/worksheets/sheet1.xml\" ContentType=\"$t.worksheet+xml\"/><Override PartName=\"/xl/styles.xml\" ContentType=\"$t.styles+xml\"/></Types>");
        $zip->addFromString('_rels/.rels', $x . "<Relationships xmlns=\"$p/relationships\"><Relationship Id=\"rId1\" Type=\"$o/officeDocument\" Target=\"xl/workbook.xml\"/></Relationships>");
        $zip->addFromString('xl/workbook.xml', $x . "<workbook xmlns=\"$m\" xmlns:r=\"$o\"><sheets><sheet name=\"Resultados\" sheetId=\"1\" r:id=\"rId1\"/></sheets></workbook>");
        $zip->addFromString('xl/_rels/workbook.xml.rels', $x . "<Relationships xmlns=\"$p/relationships\"><Relationship Id=\"rId1\" Type=\"$o/worksheet\" Target=\"worksheets/sheet1.xml\"/><Relationship Id=\"rId2\" Type=\"$o/styles\" Target=\"styles.xml\"/></Relationships>");
        $zip->addFromString('xl/styles.xml', $x . "<styleSheet xmlns=\"$m\"><fonts count=\"1\"><font/></fonts><fills>$rellenos</fills><borders count=\"1\"><border/></borders><cellStyleXfs count=\"1\"><xf/></cellStyleXfs><cellXfs>$formatos</cellXfs></styleSheet>");
        $zip->addFromString('xl/worksheets/sheet1.xml', $x . "<worksheet xmlns=\"$m\"><sheetData>$filas</sheetData>" . ($rangos ? "<mergeCells>$rangos</mergeCells>" : '') . '</worksheet>');
        $zip->close();
        readfile($ruta);
        unlink($ruta);
    }
}
