<?php
require '../clases/Prestamo.php';
require '../recursos/acceso.php';
exigir_rol(array('admin'));
require '../recursos/encabezado.php';
$id = isset($_GET['id']) ? (int) $_GET['id'] : 0;
$d = $id ? (new Prestamo())->uno($id) : false;
?>
<form method="post" action="../modulos/Control_Prestamo.php">
<?php echo campo_token(); ?>
<input type="hidden" name="id" value="<?php echo $id; ?>">
<input type="hidden" name="dml" value="<?php echo $id ? 'update' : 'insert'; ?>">
<label>Material <input name="material_id" value="<?php echo $d ? e($d['material_id']) : ''; ?>"></label>
<label>Persona <input name="persona_id" value="<?php echo $d ? e($d['persona_id']) : ''; ?>"></label>
<label>Fecha <input name="fecha" value="<?php echo $d ? e($d['fecha']) : ''; ?>"></label>
<button>Guardar</button>
</form>
<?php require '../recursos/pie.php';
