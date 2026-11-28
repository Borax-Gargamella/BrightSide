# DAO

Database access, one DAO per subsystem (SDD 3.2.2, `docs/conventions.md` section 1.1).
Each subsystem has `<code>_dao_interface.py` (`<Name>DAOInterface`, abstract) and `<code>_dao.py` (`<Name>DAO`).
Write inside `with transaction():` (`base.py`), which commits, rolls back on error and raises `DataPersistenceError`.
Owned by the skeleton owner: ask before changing.
