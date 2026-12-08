"""Change the authenticated PostgreSQL user's own password."""

from .commerce import UserError


def validate_password(current, new, repeated):
    if not current:
        raise UserError("Введите текущий пароль.")
    if len(new) < 8:
        raise UserError("Новый пароль должен содержать не менее 8 символов.")
    if "\x00" in current or "\x00" in new:
        raise UserError("Пароль содержит недопустимый символ.")
    if new != repeated:
        raise UserError("Новый пароль и подтверждение не совпадают.")
    if new == current:
        raise UserError("Новый пароль должен отличаться от текущего.")


class PostgresAccount:
    def change_password(self, current, new, repeated):
        from psycopg import sql

        self._require("password")
        validate_password(current, new, repeated)
        identity = self.connection.info.user
        endpoint = dict(host=self.connection.info.host, port=self.connection.info.port,
                        dbname=self.connection.info.dbname, user=identity)
        if address := self.connection.info.hostaddr:
            endpoint["hostaddr"] = address

        with self.connection.transaction():
            # Serialize password changes made by BookShop for this login.
            self._query(
                "SELECT pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(%s, 0))",
                ("bookshop.password:" + identity,)
            )
            try:
                proof = self.driver.connect(**endpoint, password=current, autocommit=True,
                                            connect_timeout=5, require_auth="scram-sha-256",
                                            options="-c statement_timeout=7000")
            except self.driver.OperationalError:
                raise UserError(
                    "Текущий пароль не подтверждён. Проверьте пароль и подключение по SCRAM."
                ) from None
            with proof:
                try:
                    encoding = proof.info.encoding
                    verifier = proof.pgconn.encrypt_password(
                        new.encode(encoding), identity.encode(encoding), b"scram-sha-256"
                    ).decode("ascii")
                    # PostgreSQL utility commands accept SQL literals, not server bind parameters.
                    # The value sent here is the verifier, never the cleartext password.
                    proof.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(
                        sql.Identifier(identity), sql.Literal(verifier)
                    ))
                except (self.driver.Error, UnicodeError):
                    raise UserError("PostgreSQL не смог изменить пароль. Проверьте настройки учётной записи.") from None
