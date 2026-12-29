<?php
require '../clases/Proveedor.php';
require '../recursos/acceso.php';
exigir_rol(array('admin'));
require '../recursos/encabezado.php';
$id = isset($_GET['id']) ? (int) $_GET['id'] : 0;
$d = $id ? (new Proveedor())->uno($id) : false;
?>
<form method="post" action="../modulos/Control_Proveedor.php">
<?php echo campo_token(); ?>
<input type="hidden" name="id" value="<?php echo $id; ?>">
<input type="hidden" name="dml" value="<?php echo $id ? 'update' : 'insert'; ?>">
<label>Nombre <input name="nombre" value="<?php echo $d ? e($d['nombre']) : ''; ?>"></label>
<label>Contacto <input name="contacto" value="<?php echo $d ? e($d['contacto']) : ''; ?>"></label>
<label>Telefono <input name="telefono" value="<?php echo $d ? e($d['telefono']) : ''; ?>"></label>
<button>Guardar</button>
</form>
<?php require '../recursos/pie.php';
