CREATE DATABASE IF NOT EXISTS toponimika_komi CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE toponimika_komi;

CREATE TABLE IF NOT EXISTS role (
 id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
 name VARCHAR(40) NOT NULL,
 PRIMARY KEY (id), UNIQUE KEY uniq_role_name (name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS user_account (
 id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
 login VARCHAR(80) NOT NULL,
 password_hash VARCHAR(160) NOT NULL,
 role_id BIGINT UNSIGNED NOT NULL,
 is_active BOOLEAN NOT NULL DEFAULT TRUE,
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY (id), UNIQUE KEY uniq_user_account_login (login), KEY idx_user_account_role_id (role_id),
 CONSTRAINT fk_user_account_role FOREIGN KEY (role_id) REFERENCES role(id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS district (
 id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
 name VARCHAR(120) NOT NULL,
 PRIMARY KEY (id), UNIQUE KEY uniq_district_name (name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS toponym (
 id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
 name VARCHAR(255) NOT NULL,
 object_type VARCHAR(80) NOT NULL,
 district_id BIGINT UNSIGNED NULL,
 language VARCHAR(80) NULL,
 latitude DECIMAL(9,6) NULL,
 longitude DECIMAL(9,6) NULL,
 status VARCHAR(30) NOT NULL DEFAULT 'На проверке',
 meaning TEXT NULL,
 created_by BIGINT UNSIGNED NULL,
 updated_by BIGINT UNSIGNED NULL,
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
 deleted_at TIMESTAMP NULL,
 PRIMARY KEY (id),
 KEY idx_toponym_name (name), KEY idx_toponym_district_id (district_id), KEY idx_toponym_status (status), KEY idx_toponym_object_type (object_type),
 CONSTRAINT fk_toponym_district FOREIGN KEY (district_id) REFERENCES district(id) ON DELETE SET NULL,
 CONSTRAINT fk_toponym_created_by FOREIGN KEY (created_by) REFERENCES user_account(id) ON DELETE SET NULL,
 CONSTRAINT fk_toponym_updated_by FOREIGN KEY (updated_by) REFERENCES user_account(id) ON DELETE SET NULL,
 CONSTRAINT chk_toponym_latitude CHECK (latitude IS NULL OR latitude BETWEEN -90 AND 90),
 CONSTRAINT chk_toponym_longitude CHECK (longitude IS NULL OR longitude BETWEEN -180 AND 180),
 CONSTRAINT chk_toponym_status CHECK (status IN ('На проверке','Подтвержден'))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS toponym_name (
 id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
 toponym_id BIGINT UNSIGNED NOT NULL,
 name VARCHAR(255) NOT NULL,
 language VARCHAR(80) NULL,
 PRIMARY KEY (id), KEY idx_toponym_name_name (name), KEY idx_toponym_name_toponym_id (toponym_id),
 CONSTRAINT fk_toponym_name_toponym FOREIGN KEY (toponym_id) REFERENCES toponym(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS source (
 id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
 title VARCHAR(500) NOT NULL,
 author VARCHAR(255) NULL,
 source_type VARCHAR(60) NULL,
 url VARCHAR(1000) NULL,
 access_date DATE NULL,
 notes TEXT NULL,
 PRIMARY KEY (id), UNIQUE KEY uniq_source_title (title(190))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS toponym_source (
 toponym_id BIGINT UNSIGNED NOT NULL,
 source_id BIGINT UNSIGNED NOT NULL,
 PRIMARY KEY (toponym_id, source_id), KEY idx_toponym_source_source_id (source_id),
 CONSTRAINT fk_toponym_source_toponym FOREIGN KEY (toponym_id) REFERENCES toponym(id) ON DELETE CASCADE,
 CONSTRAINT fk_toponym_source_source FOREIGN KEY (source_id) REFERENCES source(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS map_layer (
 id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
 name VARCHAR(160) NOT NULL,
 description TEXT NULL,
 projection VARCHAR(80) NULL,
 updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
 PRIMARY KEY (id), UNIQUE KEY uniq_map_layer_name (name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS audit_log (
 id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
 user_id BIGINT UNSIGNED NULL,
 action VARCHAR(60) NOT NULL,
 entity_name VARCHAR(80) NULL,
 entity_id BIGINT UNSIGNED NULL,
 details VARCHAR(500) NULL,
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY (id), KEY idx_audit_log_user_created (user_id,created_at), KEY idx_audit_log_created_at (created_at),
 CONSTRAINT fk_audit_log_user FOREIGN KEY (user_id) REFERENCES user_account(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS api_cache (
 id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
 cache_key VARCHAR(255) NOT NULL,
 source_url VARCHAR(1000) NOT NULL,
 response_body MEDIUMTEXT NOT NULL,
 fetched_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
 expires_at TIMESTAMP NULL,
 PRIMARY KEY (id), UNIQUE KEY uniq_api_cache_key (cache_key), KEY idx_api_cache_expires_at (expires_at)
) ENGINE=InnoDB;

INSERT IGNORE INTO role(name) VALUES ('Пользователь'),('Администратор');
