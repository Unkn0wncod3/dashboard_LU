-- Der Passwort-Hash wird ausschließlich als gebundener Parameter übergeben.
UPDATE users SET password_hash = %s WHERE id = %s AND active;
