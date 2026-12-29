def resumen(con):
    """Préstamos por estado. La coordinación sigue aparte los renovados."""
    return dict(con.execute("SELECT estado, count(*) FROM prestamos GROUP BY estado"))
