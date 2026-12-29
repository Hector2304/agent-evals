<?php
require '../clases/Pago.php';
require '../recursos/acceso.php';
exigir_rol(array('admin'));
require '../recursos/encabezado.php';
$id = isset($_GET['id']) ? (int) $_GET['id'] : 0;
$d = $id ? (new Pago())->uno($id) : false;
?>
<form method="post" action="../modulos/Control_Pago.php">
<?php echo campo_token(); ?>
<input type="hidden" name="id" value="<?php echo $id; ?>">
<input type="hidden" name="dml" value="<?php echo $id ? 'update' : 'insert'; ?>">
<label>Persona <input name="persona_id" value="<?php echo $d ? e($d['persona_id']) : ''; ?>"></label>
<label>Taller <input name="taller_id" value="<?php echo $d ? e($d['taller_id']) : ''; ?>"></label>
<label>Monto <input name="monto" value="<?php echo $d ? e($d['monto']) : ''; ?>"></label>
<button>Guardar</button>
</form>
<?php require '../recursos/pie.php';
