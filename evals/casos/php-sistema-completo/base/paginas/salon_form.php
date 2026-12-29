<?php
require '../clases/Salon.php';
require '../recursos/acceso.php';
exigir_rol(array('admin'));
require '../recursos/encabezado.php';
$id = isset($_GET['id']) ? (int) $_GET['id'] : 0;
$d = $id ? (new Salon())->uno($id) : false;
?>
<form method="post" action="../modulos/Control_Salon.php">
<?php echo campo_token(); ?>
<input type="hidden" name="id" value="<?php echo $id; ?>">
<input type="hidden" name="dml" value="<?php echo $id ? 'update' : 'insert'; ?>">
<label>Nombre <input name="nombre" value="<?php echo $d ? e($d['nombre']) : ''; ?>"></label>
<label>Edificio <input name="edificio" value="<?php echo $d ? e($d['edificio']) : ''; ?>"></label>
<label>Lugares <input name="lugares" value="<?php echo $d ? e($d['lugares']) : ''; ?>"></label>
<button>Guardar</button>
</form>
<?php require '../recursos/pie.php';
