use serde::{de::DeserializeOwned, Serialize};
use std::{
    fs::{self, File, OpenOptions},
    io,
    path::PathBuf,
};

pub struct ProcessLock {
    path: PathBuf,
    _file: File,
}

impl Drop for ProcessLock {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.path);
    }
}

#[derive(Clone)]
pub struct JsonStateStore {
    path: PathBuf,
    lock_path: PathBuf,
}

impl JsonStateStore {
    pub fn new(path: PathBuf) -> Self {
        let lock_path = PathBuf::from(format!("{}.lock", path.display()));
        Self { path, lock_path }
    }

    pub fn load<T: DeserializeOwned + Default>(&self) -> io::Result<T> {
        if !self.path.exists() {
            return Ok(T::default());
        }
        let bytes = fs::read(&self.path)?;
        serde_json::from_slice(&bytes)
            .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))
    }

    pub fn persist<T: Serialize>(&self, value: &T) -> io::Result<()> {
        if let Some(parent) = self.path.parent() {
            fs::create_dir_all(parent)?;
        }
        let temporary = self
            .path
            .with_extension(format!("tmp.{}", std::process::id()));
        fs::write(
            &temporary,
            serde_json::to_vec_pretty(value).map_err(io::Error::other)?,
        )?;
        fs::rename(temporary, &self.path)
    }

    pub fn acquire(&self) -> io::Result<ProcessLock> {
        if let Some(parent) = self.lock_path.parent() {
            fs::create_dir_all(parent)?;
        }
        let file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&self.lock_path)?;
        Ok(ProcessLock {
            path: self.lock_path.clone(),
            _file: file,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    #[test]
    fn lock_is_exclusive_and_released() {
        let directory = tempdir().unwrap();
        let store = JsonStateStore::new(directory.path().join("state.json"));
        let first = store.acquire().unwrap();
        assert!(store.acquire().is_err());
        drop(first);
        assert!(store.acquire().is_ok());
    }

    #[test]
    fn state_round_trips_and_corruption_is_rejected() {
        let directory = tempdir().unwrap();
        let store = JsonStateStore::new(directory.path().join("state.json"));
        let value = serde_json::json!({"sequence": 7, "position": "0.2"});
        store.persist(&value).unwrap();
        let restored: serde_json::Value = store.load().unwrap();
        assert_eq!(restored["sequence"], 7);
        fs::write(directory.path().join("state.json"), b"not-json").unwrap();
        assert!(store.load::<serde_json::Value>().is_err());
    }
}
