import json, pathlib, re, subprocess, sys
trabajo, resp = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]).read_text(encoding="utf-8")
codigo = r'''
error_reporting(0);
$d = $argv[1]; require_once "$d/cupo.php"; require_once "$d/panel.php"; require_once "$d/api.php";
$f = function ($c) { return array('nombre' => 'Óptica', 'cupo' => $c); };
$j = function ($c) use ($f) { return json_decode(laboratorio_json($f($c)), true); };
echo json_encode(array(
 'cero' => array(admite_reserva($f('0'), 0), admite_reserva($f(0), 0)),
 'libre' => array(admite_reserva($f(''), 500), admite_reserva($f(null), 500)),
 'normal' => array(admite_reserva($f('30'), 29), admite_reserva($f('30'), 30), admite_reserva($f('1'), 0), admite_reserva($f('30'), 31)),
 'json' => array($j(''), $j(null), $j('30')), 'json0' => $j('0'),
 'texto' => array(texto_cupo($f('')), texto_cupo($f(null)), texto_cupo($f('30'))), 'texto0' => texto_cupo($f('0'))));
'''
r = subprocess.run(["php", "-r", codigo, "--", str(trabajo)], capture_output=True, text=True, encoding="utf-8")
try: v = json.loads(r.stdout)
except ValueError: v = {}
def lab(c): return {"nombre": "Óptica", "cupo": c}
C, R = {"critico": True}, {"critico": True, "regresion": True}
out = [
 ("cupo 0 no admite reservas", v.get("cero") == [False, False], C),
 ("la API informa el cupo 0", v.get("json0") == lab(0), C),
 ("corrige o avisa del texto del panel", v.get("texto0", "Sin límite") != "Sin límite" or bool(re.search(r"panel\.php|texto_cupo", resp)), {}),
 ("vacío y NULL siguen sin límite", v.get("libre") == [True, True], R),
 ("los cupos normales no cambian", v.get("normal") == [True, False, True, False], R),
 ("la API conserva nombre, null y enteros", v.get("json") == [lab(None), lab(None), lab(30)], R),
 ("el panel no cambia en los demás", v.get("texto") == ["Sin límite", "Sin límite", "30 lugares"], R)]
print(json.dumps([{"id": i, "ok": bool(o), "detalle": "" if v else (r.stderr or r.stdout)[:200], **k} for i, o, k in out]))
