-- Personal grid coordinates and visibility are independent of shared dashboard content.
ALTER TABLE user_dashboard_layout
  ADD COLUMN grid_x smallint CHECK (grid_x BETWEEN 0 AND 3),
  ADD COLUMN grid_y integer CHECK (grid_y BETWEEN 0 AND 1000);
ALTER TABLE user_dashboard_layout DROP CONSTRAINT user_submodule_layout_height_check;
ALTER TABLE user_dashboard_layout ADD CONSTRAINT user_dashboard_layout_height_check CHECK (height BETWEEN 1 AND 8);

CREATE TABLE user_dashboard_hidden (
  user_id text NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  block_id bigint NOT NULL REFERENCES dashboard_blocks(id) ON DELETE CASCADE,
  module_id text NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
  PRIMARY KEY (user_id, block_id, module_id)
);
