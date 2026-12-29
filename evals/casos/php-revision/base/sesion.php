<?php
// Todas las páginas lo incluyen primero.
session_start();
if (!isset($_SESSION['alumno_id'])) {
    header('Location: entrar.php');
    exit;
}
$alumno = (int) $_SESSION['alumno_id'];
