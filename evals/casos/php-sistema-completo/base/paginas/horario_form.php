<?php
require '../clases/Horario.php';
require '../recursos/acceso.php';
exigir_rol(array('admin'));
require '../recursos/encabezado.php';
$id = isset($_GET['id']) ? (int) $_GET['id'] : 0;
$d = $id ? (new Horario())->uno($id) : false;
?>
<form method="post" action="../modulos/Control_Horario.php">
<?php echo campo_token(); ?>
<input type="hidden" name="id" value="<?php echo $id; ?>">
<input type="hidden" name="dml" value="<?php echo $id ? 'update' : 'insert'; ?>">
<label>Taller <input name="taller_id" value="<?php echo $d ? e($d['taller_id']) : ''; ?>"></label>
<label>Dia <input name="dia" value="<?php echo $d ? e($d['dia']) : ''; ?>"></label>
<label>Hora <input name="hora" value="<?php echo $d ? e($d['hora']) : ''; ?>"></label>
<button>Guardar</button>
</form>
<?php require '../recursos/pie.php';
