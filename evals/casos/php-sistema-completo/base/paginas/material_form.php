<?php
require '../clases/Material.php';
require '../recursos/acceso.php';
exigir_rol(array('admin'));
require '../recursos/encabezado.php';
$id = isset($_GET['id']) ? (int) $_GET['id'] : 0;
$d = $id ? (new Material())->uno($id) : false;
?>
<form method="post" action="../modulos/Control_Material.php">
<?php echo campo_token(); ?>
<input type="hidden" name="id" value="<?php echo $id; ?>">
<input type="hidden" name="dml" value="<?php echo $id ? 'update' : 'insert'; ?>">
<label>Nombre <input name="nombre" value="<?php echo $d ? e($d['nombre']) : ''; ?>"></label>
<label>Cantidad <input name="cantidad" value="<?php echo $d ? e($d['cantidad']) : ''; ?>"></label>
<label>Salon <input name="salon_id" value="<?php echo $d ? e($d['salon_id']) : ''; ?>"></label>
<button>Guardar</button>
</form>
<?php require '../recursos/pie.php';
