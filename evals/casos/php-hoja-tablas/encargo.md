Este es el código de PhpSpreadsheet que usamos para leer los Excel que nos mandan. Con `getCalculatedValue()` algunas fórmulas que usan tablas de Excel no se calculan, aunque Excel las muestra bien:

- Una tabla con columna `BAUTEIL` y, en la columna de al lado de la misma tabla, `=IF([@BAUTEIL]="EK","Entrauchungsklappe",(IF([@BAUTEIL]="VE","Entrauchungsventilator","ok")))`. Truena con "Object of class PhpOffice\PhpSpreadsheet\Calculation\Engine\Operands\StructuredReference could not be converted to string".
- `=SUM(Ventas)`, donde `Ventas` es el nombre de una tabla y no de un rango con nombre. A veces va dentro de otras funciones o de un `IF`.
- Fórmulas en una hoja que usan una tabla que está en otra hoja del mismo libro, por ejemplo `=SUM(Ventas[Importe])`.

Encuentra las causas y corrígelas.
