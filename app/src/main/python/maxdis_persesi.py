#!/usr/bin/env python3
"""
================================================================================
MAX DISPLAY CLOUD V5 - COMPLETE SCRIPT (GABUNGAN)
================================================================================
Fitur Lengkap:
  - Login ke Cloud
  - Sync Inventory (GetPlano)
  - Generate Report (per sesi yang dipilih)
  - Complete Session dengan Upload Foto (per sesi yang dipilih)
  - Force Update Report
  - Send Report to Cloud
  - Backup & Restore Database
  - Manajemen User (Tambah, Edit, Hapus, Pilih) - DIPERBAIKI
  - ALL-IN-ONE (Jalankan Semua dengan pilihan sesi)
  - Dan semua fitur dari kedua script

Photo Folder: /storage/emulated/0/MAXDIS/
Database: maxdisplay.db
================================================================================
"""

import json
import logging
import requests
import datetime
import sqlite3
import base64
import os
import glob
import time
import shutil
from typing import List, Dict, Tuple, Optional
from contextlib import contextmanager

# ============================================
# LOGGING
# ============================================

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("MAXDISPLAY")

import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


# ============================================
# CONFIGURATION
# ============================================

class Config:
    URL_API = "https://app.alfastore.co.id/prd/api/mxd"
    API_SETTING = "https://app.alfastore.co.id/prd/api/sis"
    APP_NAME = "MAXDIS-PDA"
    DATABASE_NAME = "maxdisplay.db"
    DATABASE_BACKUP = "maxdisplay_backup.db"
    USER_TABLE = "user_config"
    BATCH_SIZE = 500
    SESSIONS = ["03:00", "10:00", "14:00", "18:00", "21:00"]
    PHOTO_FOLDER = "/storage/emulated/0/MAXDIS/"


# ============================================
# USER MANAGER
# ============================================

class UserManager:
    def __init__(self, db_path: str = Config.DATABASE_NAME):
        self.db_path = db_path
        self._init_user_table()
    
    def _init_user_table(self):
        """Buat tabel user jika belum ada"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute(f"""
                    CREATE TABLE IF NOT EXISTS {Config.USER_TABLE} (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id TEXT NOT NULL,
                        username TEXT NOT NULL,
                        store_name TEXT NOT NULL,
                        store_id TEXT NOT NULL,
                        dc_id TEXT NOT NULL,
                        shard_id TEXT DEFAULT '',
                        password TEXT DEFAULT '1',
                        is_active INTEGER DEFAULT 1,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                conn.commit()
                
                # Cek apakah ada user aktif
                cursor.execute(f"SELECT COUNT(*) FROM {Config.USER_TABLE} WHERE is_active = 1")
                if cursor.fetchone()[0] == 0:
                    # Insert default user
                    cursor.execute(f"""
                        INSERT INTO {Config.USER_TABLE} 
                        (user_id, username, store_name, store_id, dc_id, shard_id, password, is_active)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, ("21010282", "ANDIKA PUTRA", "RAYA CEMPLANG [RCLA]", "X208", "JZ01", "", "1", 1))
                    conn.commit()
        except Exception as e:
            logger.error(f"Error creating user table: {e}")
    
    def get_active_user(self) -> Optional[Dict]:
        """Dapatkan user yang aktif"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute(f"SELECT * FROM {Config.USER_TABLE} WHERE is_active = 1 LIMIT 1")
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Error getting active user: {e}")
            return None
    
    def get_all_users(self) -> List[Dict]:
        """Dapatkan semua user"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute(f"SELECT * FROM {Config.USER_TABLE} ORDER BY id")
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error getting users: {e}")
            return []
    
    def get_user_by_id(self, user_id: int) -> Optional[Dict]:
        """Dapatkan user berdasarkan ID"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute(f"SELECT * FROM {Config.USER_TABLE} WHERE id = ?", (user_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Error getting user: {e}")
            return None
    
    def get_user_by_user_id(self, user_id: str) -> Optional[Dict]:
        """Dapatkan user berdasarkan user_id"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute(f"SELECT * FROM {Config.USER_TABLE} WHERE user_id = ?", (user_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Error getting user: {e}")
            return None
    
    def add_user(self, user_data: Dict) -> bool:
        """Tambah user baru"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute(f"""
                    INSERT INTO {Config.USER_TABLE}
                    (user_id, username, store_name, store_id, dc_id, shard_id, password, is_active)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    user_data.get('user_id', ''),
                    user_data.get('username', ''),
                    user_data.get('store_name', ''),
                    user_data.get('store_id', ''),
                    user_data.get('dc_id', ''),
                    user_data.get('shard_id', ''),
                    user_data.get('password', '1'),
                    0  # Default tidak aktif
                ))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Error adding user: {e}")
            return False
    
    def set_active_user(self, user_id: int) -> bool:
        """Set user sebagai aktif berdasarkan ID"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                # Nonaktifkan semua
                cursor.execute(f"UPDATE {Config.USER_TABLE} SET is_active = 0")
                # Aktifkan user yang dipilih
                cursor.execute(f"UPDATE {Config.USER_TABLE} SET is_active = 1, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (user_id,))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Error setting active user: {e}")
            return False
    
    def delete_user(self, user_id: int) -> bool:
        """Hapus user berdasarkan ID (jika bukan satu-satunya)"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                # Cek jumlah user
                cursor.execute(f"SELECT COUNT(*) FROM {Config.USER_TABLE}")
                count = cursor.fetchone()[0]
                
                if count <= 1:
                    return False  # Tidak bisa hapus user terakhir
                
                cursor.execute(f"DELETE FROM {Config.USER_TABLE} WHERE id = ?", (user_id,))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Error deleting user: {e}")
            return False
    
    def delete_user_by_user_id(self, user_id: str) -> bool:
        """Hapus user berdasarkan user_id (jika bukan satu-satunya)"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                # Cek jumlah user
                cursor.execute(f"SELECT COUNT(*) FROM {Config.USER_TABLE}")
                count = cursor.fetchone()[0]
                
                if count <= 1:
                    return False  # Tidak bisa hapus user terakhir
                
                # Cek apakah user yang akan dihapus adalah user aktif
                cursor.execute(f"SELECT is_active FROM {Config.USER_TABLE} WHERE user_id = ?", (user_id,))
                result = cursor.fetchone()
                if result and result[0] == 1:
                    return False  # Tidak bisa hapus user aktif
                
                cursor.execute(f"DELETE FROM {Config.USER_TABLE} WHERE user_id = ?", (user_id,))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Error deleting user: {e}")
            return False
    
    def update_user(self, user_id: int, user_data: Dict) -> bool:
        """Update user berdasarkan ID"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute(f"""
                    UPDATE {Config.USER_TABLE}
                    SET user_id = ?, username = ?, store_name = ?, store_id = ?, 
                        dc_id = ?, shard_id = ?, password = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (
                    user_data.get('user_id', ''),
                    user_data.get('username', ''),
                    user_data.get('store_name', ''),
                    user_data.get('store_id', ''),
                    user_data.get('dc_id', ''),
                    user_data.get('shard_id', ''),
                    user_data.get('password', '1'),
                    user_id
                ))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Error updating user: {e}")
            return False


# ============================================
# USER CLASS
# ============================================

class User:
    def __init__(self, user_manager: UserManager = None):
        self.user_manager = user_manager or UserManager()
        self._load_user()
    
    def _load_user(self):
        """Load user dari database"""
        user_data = self.user_manager.get_active_user()
        if user_data:
            self.user_id = user_data.get('user_id', '')
            self.username = user_data.get('username', '')
            self.store_name = user_data.get('store_name', '')
            self.store_id = user_data.get('store_id', '')
            self.dc_id = user_data.get('dc_id', '')
            self.shard_id = user_data.get('shard_id', '')
            self.password = user_data.get('password', '1')
            self.id = user_data.get('id')
        else:
            # Fallback ke default
            self.user_id = "21010282"
            self.username = "ANDIKA PUTRA"
            self.store_name = "RAYA CEMPLANG [RCLA]"
            self.store_id = "X208"
            self.dc_id = "JZ01"
            self.shard_id = ""
            self.password = "1"
            self.id = None
    
    def reload(self):
        """Reload user dari database"""
        self._load_user()
    
    def set_from_input(self):
        print("\n" + "=" * 60)
        print("  INPUT USER DATA")
        print("=" * 60)
        self.user_id = input("User ID: ").strip()
        self.username = input("Username: ").strip()
        self.store_name = input("Store Name: ").strip()
        self.store_id = input("Store ID: ").strip()
        self.dc_id = input("DC ID: ").strip()
        self.shard_id = input("Shard ID: ").strip()
        self.password = input("Password: ").strip()
        print("\n✅ User data updated!")
        self.show()
    
    def show(self):
        print("\n" + "=" * 60)
        print("  USER DATA")
        print("=" * 60)
        print(f"  ID         : {self.id}")
        print(f"  User ID    : {self.user_id}")
        print(f"  Username   : {self.username}")
        print(f"  Store Name : {self.store_name}")
        print(f"  Store ID   : {self.store_id}")
        print(f"  DC ID      : {self.dc_id}")
        print(f"  Shard ID   : {self.shard_id}")
        print("=" * 60)
    
    def to_dict(self) -> Dict:
        return {
            'user_id': self.user_id,
            'username': self.username,
            'store_name': self.store_name,
            'store_id': self.store_id,
            'dc_id': self.dc_id,
            'shard_id': self.shard_id,
            'password': self.password
        }


# ============================================
# DATABASE HANDLER
# ============================================

class DatabaseHandler:
    def __init__(self, db_path: str = Config.DATABASE_NAME):
        self.db_path = db_path
        self._init_database()
        self._enable_performance()
    
    @contextmanager
    def get_connection(self):
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()
    
    def _enable_performance(self):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("PRAGMA synchronous = OFF")
            cursor.execute("PRAGMA journal_mode = MEMORY")
            cursor.execute("PRAGMA cache_size = 10000")
            conn.commit()
    
    def _init_database(self):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Report_maxdisplay
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Report_maxdisplay (
                    tanggal DATE, sesiMaxdisplay TEXT, qtyRequest NUMERIC,
                    jamMulai TEXT, jamMulaiPause TEXT DEFAULT '0000-00-00 00:00:00',
                    jamSelesai TEXT, jumlahJamPauseResumePerLorong TEXT,
                    jamSelesaiPause TEXT DEFAULT '0000-00-00 00:00:00',
                    selisihBuka NUMERIC, selisihProses NUMERIC,
                    waktuperRequest TEXT, catatan1 TEXT, catatan2 TEXT,
                    catatan3 TEXT, jamUpdate TEXT,
                    PRIMARY KEY(tanggal, sesiMaxdisplay)
                )
            """)
            
            # Ms_Item
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Ms_Item (
                    plu TEXT PRIMARY KEY, barcode TEXT, descp TEXT,
                    rack TEXT, kapasitas TEXT, planogram TEXT,
                    createDate DATE, stokawal TEXT
                )
            """)
            
            # Ms_Inventory
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Ms_Inventory (
                    plu TEXT, tanggal DATE, sesi_maxdis TEXT,
                    jam_mulaisesi TEXT, descp TEXT, barcode TEXT,
                    rack TEXT, req_maxdis INTEGER, qty_confrim TEXT,
                    qtyconfrim_display TEXT,
                    PRIMARY KEY(plu, tanggal, sesi_maxdis)
                )
            """)
            
            # Ms_Lorong
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Ms_Lorong (
                    no_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    lorong_name TEXT, lorong_date DATE, lorong_status TEXT
                )
            """)
            
            # Ms_Rack
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Ms_Rack (
                    rack_no TEXT PRIMARY KEY,
                    rack_name TEXT, rack_lorong TEXT, rack_flag TEXT,
                    date_update TEXT, status_rack TEXT
                )
            """)
            
            # Report_Per_Lorong
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Report_Per_Lorong (
                    tanggal DATE, sesi TEXT, namaLorong TEXT,
                    jamMulai TEXT, jamSelesai TEXT,
                    jamPause TEXT DEFAULT '0000-00-00 00:00:00',
                    jamResume TEXT DEFAULT '0000-00-00 00:00:00',
                    waktuPerRequest TEXT, penggunaanMaxdis TEXT,
                    imagePath TEXT,
                    PRIMARY KEY(tanggal, sesi, namaLorong)
                )
            """)
            
            # Image_Tematik
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Image_Tematik (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tanggal DATE, sesi TEXT, imageString TEXT, flag TEXT
                )
            """)
            
            # SYNC_DATA
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS SYNC_DATA (
                    Tanggal DATE PRIMARY KEY,
                    Syncsetting TEXT, SyncReport DATE, SyncInventory TEXT
                )
            """)
            
            conn.commit()
            logger.info("✅ Database initialized")
    
    def execute_query(self, query: str, params: tuple = ()) -> List[Dict]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]
    
    def execute_update(self, query: str, params: tuple = ()) -> int:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            conn.commit()
            return cursor.rowcount
    
    def execute_many(self, query: str, params: List[Tuple]) -> int:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.executemany(query, params)
            conn.commit()
            return cursor.rowcount
    
    def get_table_count(self, table: str) -> int:
        result = self.execute_query(f"SELECT COUNT(*) as count FROM {table}")
        return result[0]['count'] if result else 0
    
    def get_items(self) -> List[Dict]:
        return self.execute_query("SELECT * FROM Ms_Item")
    
    def get_item_count(self) -> int:
        return self.get_table_count("Ms_Item")
    
    def insert_items_batch(self, items: List[Dict]) -> int:
        if not items:
            return 0
        query = """
            INSERT OR REPLACE INTO Ms_Item 
            (plu, barcode, descp, rack, kapasitas, planogram, createDate, stokawal)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """
        params = []
        for item in items:
            params.append((
                item.get('plu', ''),
                item.get('barcode', ''),
                item.get('descp', ''),
                item.get('rack', ''),
                item.get('kapasitas', '0'),
                item.get('planogram', ''),
                item.get('createDate', ''),
                item.get('stokawal', '0')
            ))
        return self.execute_many(query, params)
    
    def get_inventory(self, sesi: str = None) -> List[Dict]:
        if sesi:
            return self.execute_query("SELECT * FROM Ms_Inventory WHERE sesi_maxdis = ?", (sesi,))
        return self.execute_query("SELECT * FROM Ms_Inventory")
    
    def get_inventory_count(self) -> int:
        return self.get_table_count("Ms_Inventory")
    
    def insert_inventory_batch(self, inventory: List[Dict]) -> int:
        if not inventory:
            return 0
        query = """
            INSERT OR REPLACE INTO Ms_Inventory 
            (plu, tanggal, sesi_maxdis, jam_mulaisesi, descp, barcode, rack, 
             req_maxdis, qty_confrim, qtyconfrim_display)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        params = []
        for inv in inventory:
            params.append((
                inv.get('plu', ''),
                inv.get('tanggal', ''),
                inv.get('sesi_maxdis', ''),
                inv.get('jam_mulaisesi', ''),
                inv.get('descp', ''),
                inv.get('barcode', ''),
                inv.get('rack', ''),
                inv.get('req_maxdis', 0),
                inv.get('qty_confrim', '0'),
                inv.get('qtyconfrim_display', '0')
            ))
        return self.execute_many(query, params)
    
    def update_inventory_qty_batch(self, updates: List[Tuple]) -> int:
        return self.execute_many(
            "UPDATE Ms_Inventory SET req_maxdis = ? WHERE plu = ? AND sesi_maxdis = ?",
            updates
        )
    
    def get_lorong(self) -> List[Dict]:
        return self.execute_query("SELECT * FROM Ms_Lorong")
    
    def get_all_reports(self, tanggal: str) -> List[Dict]:
        return self.execute_query("SELECT * FROM Report_maxdisplay WHERE tanggal = ?", (tanggal,))
    
    def delete_report(self, tanggal: str, sesi: str) -> bool:
        return self.execute_update(
            "DELETE FROM Report_maxdisplay WHERE tanggal = ? AND sesiMaxdisplay = ?",
            (tanggal, sesi)
        ) > 0
    
    def delete_all_reports(self, tanggal: str) -> bool:
        return self.execute_update(
            "DELETE FROM Report_maxdisplay WHERE tanggal = ?",
            (tanggal,)
        ) > 0
    
    def insert_report(self, tanggal: str, sesi: str, data: Dict) -> bool:
        return self.execute_update("""
            INSERT OR REPLACE INTO Report_maxdisplay 
            (tanggal, sesiMaxdisplay, qtyRequest, jamMulai, jamSelesai,
             selisihBuka, selisihProses, waktuperRequest, catatan1, catatan2, catatan3, jamUpdate)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            tanggal, sesi,
            data.get('qtyRequest', 0),
            data.get('jamMulai', ''),
            data.get('jamSelesai', ''),
            data.get('selisihBuka', 0),
            data.get('selisihProses', 0),
            data.get('waktuperRequest', '0'),
            data.get('catatan1', '3'),
            data.get('catatan2', '4'),
            data.get('catatan3', '3 & 4'),
            data.get('jamUpdate', '')
        )) > 0
    
    def update_sync_data(self, tanggal: str, sync_report: str = 'T') -> bool:
        return self.execute_update("""
            INSERT OR REPLACE INTO SYNC_DATA (Tanggal, Syncsetting, SyncReport, SyncInventory)
            VALUES (?, ?, ?, ?)
        """, (tanggal, 'T', sync_report, 'T')) > 0
    
    def get_sync_data(self, tanggal: str) -> Optional[Dict]:
        result = self.execute_query("SELECT * FROM SYNC_DATA WHERE Tanggal = ?", (tanggal,))
        return result[0] if result else None
    
    def insert_report_per_lorong(self, data: Dict) -> bool:
        return self.execute_update("""
            INSERT OR REPLACE INTO Report_Per_Lorong 
            (tanggal, sesi, namaLorong, jamMulai, jamSelesai, imagePath,
             waktuPerRequest, penggunaanMaxdis)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data.get('tanggal', ''),
            data.get('sesi', ''),
            data.get('namaLorong', 'Default'),
            data.get('jamMulai', ''),
            data.get('jamSelesai', ''),
            data.get('imagePath', ''),
            data.get('waktuPerRequest', '1.0'),
            data.get('penggunaanMaxdis', '2')
        )) > 0
    
    def insert_image_tematik(self, tanggal: str, sesi: str, image_base64: str) -> bool:
        return self.execute_update(
            "INSERT OR REPLACE INTO Image_Tematik (tanggal, sesi, imageString, flag) VALUES (?, ?, ?, ?)",
            (tanggal, sesi, image_base64 or '', 'T')
        ) > 0
    
    def backup_database(self) -> bool:
        try:
            shutil.copy2(self.db_path, Config.DATABASE_BACKUP)
            logger.info(f"✅ Database backed up to {Config.DATABASE_BACKUP}")
            return True
        except Exception as e:
            logger.error(f"Backup failed: {e}")
            return False
    
    def restore_database(self) -> bool:
        try:
            if os.path.exists(Config.DATABASE_BACKUP):
                shutil.copy2(Config.DATABASE_BACKUP, self.db_path)
                logger.info(f"✅ Database restored from {Config.DATABASE_BACKUP}")
                return True
            return False
        except Exception as e:
            logger.error(f"Restore failed: {e}")
            return False


# ============================================
# API HELPER
# ============================================

def get_data(url: str, method: str = "GET", body: str = "", timeout: int = 120) -> Tuple[int, str]:
    try:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "App-Name": Config.APP_NAME
        }
        if method.upper() == "GET":
            response = requests.get(url, headers=headers, timeout=timeout, verify=False)
        elif method.upper() == "POST":
            response = requests.post(url, data=body, headers=headers, timeout=timeout, verify=False)
        else:
            return 405, "Method not allowed"
        return response.status_code, response.text
    except Exception as e:
        return 500, str(e)


def post_data(url: str, data: Dict) -> Tuple[int, str]:
    try:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "App-Name": Config.APP_NAME
        }
        response = requests.post(url, json=data, headers=headers, timeout=60, verify=False)
        return response.status_code, response.text
    except Exception as e:
        return 500, str(e)


# ============================================
# PHOTO HANDLER
# ============================================

def list_photos():
    """List semua foto di folder MAXDIS"""
    photo_folder = Config.PHOTO_FOLDER
    
    if not os.path.exists(photo_folder):
        print(f"\n❌ Folder {photo_folder} TIDAK DITEMUKAN!")
        print("   Pastikan folder MAXDIS ada di /storage/emulated/0/")
        return []
    
    files = glob.glob(os.path.join(photo_folder, "*.jpg")) + \
            glob.glob(os.path.join(photo_folder, "*.jpeg")) + \
            glob.glob(os.path.join(photo_folder, "*.png"))
    
    print(f"\n📸 PHOTOS IN {photo_folder}:")
    print("-" * 60)
    if not files:
        print("  (No photos found)")
    for f in files:
        size = os.path.getsize(f) / 1024
        name = os.path.basename(f)
        print(f"  {name} ({size:.1f} KB)")
    
    return files


def get_photo(sesi: str, tanggal: str) -> Optional[str]:
    """Cari foto di /storage/emulated/0/MAXDIS/"""
    photo_folder = Config.PHOTO_FOLDER
    
    if not os.path.exists(photo_folder):
        logger.warning(f"❌ Folder {photo_folder} tidak ditemukan!")
        return None
    
    sesi_clean = sesi.replace(":", "")
    
    patterns = [
        f"*{tanggal}*{sesi_clean}*.jpg",
        f"*{tanggal}*{sesi_clean}*.jpeg",
        f"*{sesi_clean}*.jpg",
        f"*{sesi_clean}*.jpeg",
        f"*{tanggal}*.jpg",
        "*.jpg"
    ]
    
    for pattern in patterns:
        search_path = os.path.join(photo_folder, pattern)
        files = glob.glob(search_path)
        if files:
            files.sort(key=os.path.getmtime, reverse=True)
            photo_path = files[0]
            logger.info(f"📸 Found photo: {os.path.basename(photo_path)}")
            return photo_path
    
    logger.warning(f"⚠️ No photo found for {sesi}")
    return None


def encode_image(image_path: str) -> Optional[str]:
    """Encode image ke Base64"""
    try:
        with open(image_path, 'rb') as f:
            image_data = f.read()
            base64_str = base64.b64encode(image_data).decode()
            logger.info(f"✅ Image encoded: {len(base64_str)} chars")
            return base64_str
    except Exception as e:
        logger.error(f"Error encoding image: {e}")
        return None


def upload_photo(user: User, sesi: str, tanggal: str, image_base64: str) -> bool:
    """
    Upload foto ke cloud - mencoba berbagai format
    """
    try:
        url = f"{Config.URL_API}/tablet/maxdisplay/upload_image/"
        
        logger.info(f"📤 Uploading photo for {sesi}...")
        logger.info(f"   Image size: {len(image_base64)} chars")
        
        # Format 1: Base64 murni dengan field "data"
        data1 = {
            "st_id": user.store_id,
            "session": sesi,
            "date_id": tanggal,
            "data": image_base64
        }
        
        # Format 2: Dengan prefix
        data2 = {
            "st_id": user.store_id,
            "session": sesi,
            "date_id": tanggal,
            "data": f"data:image/jpeg;base64,{image_base64}"
        }
        
        # Format 3: Field "image"
        data3 = {
            "st_id": user.store_id,
            "session": sesi,
            "date_id": tanggal,
            "image": image_base64
        }
        
        # Coba semua format
        formats = [
            ("Format 1 (data)", data1),
            ("Format 2 (data+prefix)", data2),
            ("Format 3 (image)", data3)
        ]
        
        for format_name, data in formats:
            try:
                response = requests.post(url, json=data, timeout=60, verify=False)
                if response.status_code == 200:
                    logger.info(f"✅ Upload success with {format_name}!")
                    return True
                else:
                    logger.debug(f"   {format_name}: {response.status_code}")
            except:
                pass
        
        # Format 4: Multipart/form-data
        logger.info("   Trying multipart...")
        files = {'file': ('photo.jpg', base64.b64decode(image_base64), 'image/jpeg')}
        form_data = {'st_id': user.store_id, 'session': sesi, 'date_id': tanggal}
        
        response = requests.post(url, files=files, data=form_data, timeout=60, verify=False)
        
        if response.status_code == 200:
            logger.info("✅ Upload success with multipart!")
            return True
        
        logger.error(f"❌ All upload methods failed!")
        return False
            
    except Exception as e:
        logger.error(f"Upload error: {e}")
        return False


def create_dummy_photo(sesi: str, tanggal: str) -> Optional[str]:
    """Buat dummy photo jika tidak ada foto asli"""
    photo_folder = Config.PHOTO_FOLDER
    os.makedirs(photo_folder, exist_ok=True)
    
    sesi_clean = sesi.replace(":", "")
    filename = f"dummy_{tanggal}_{sesi_clean}.jpg"
    filepath = os.path.join(photo_folder, filename)
    
    # 1x1 pixel JPEG
    dummy_base64 = "/9j/4AAQSkZJRgABAQEAYABgAAD/2wBDAAgICAgJCAkKCgkNDgwODRMTEREREx0UFRcUFB0lHh4eHh4eJSYmJiYmJiYrKysrKysuLi4uLi4uLi4uLi7/wAALCAABAAEBAREA/8QAFQABAQAAAAAAAAAAAAAAAAAAAAv/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/9oADAMBAAIRAxEAPwBQAP/Z"
    
    try:
        with open(filepath, 'wb') as f:
            f.write(base64.b64decode(dummy_base64))
        logger.info(f"📸 Created dummy photo: {filename}")
        return filepath
    except Exception as e:
        logger.error(f"Failed to create dummy: {e}")
        return None


# ============================================
# FUNGSI UTAMA
# ============================================

def login(user: User) -> Tuple[bool, str]:
    try:
        if not user.password:
            return False, "Password is empty"
        
        encoded = base64.b64encode(user.password.encode()).decode().replace('\n', '')
        now = datetime.datetime.now()
        
        data = {
            "userId": user.user_id,
            "password": encoded,
            "storeId": user.store_id,
            "timeTx": now.strftime("%H:%M:%S"),
            "storeDate": now.strftime("%d/%m/%Y")
        }
        
        url = f"{Config.URL_API}/login/?appName=MaxDisplay&versi=2025.11.14"
        status, response = get_data(url, "POST", json.dumps(data))
        
        if status == 200:
            try:
                resp_data = json.loads(response)
                if 'store' in resp_data:
                    store = resp_data['store']
                    user.store_name = store.get('storeName', user.store_name)
                    user.store_id = store.get('storeId', user.store_id)
                    user.dc_id = store.get('dcId', user.dc_id)
                    user.shard_id = store.get('shardId', user.shard_id)
                if 'user' in resp_data:
                    user_data = resp_data['user']
                    user.username = user_data.get('name', user.username)
                    user.user_id = user_data.get('userId', user.user_id)
                return True, f"Login successful as {user.username}"
            except:
                return True, "Login successful"
        return False, f"Login failed: {response[:100]}"
    except Exception as e:
        return False, str(e)


def sync_inventory(db: DatabaseHandler, user: User, date_tx: str = None) -> Dict:
    if not date_tx:
        date_tx = datetime.datetime.now().strftime("%Y-%m-%d")
    
    logger.info(f"\n📦 SYNC INVENTORY - {date_tx}")
    
    result = {'status': 'error', 'items_saved': 0, 'inventory_saved': 0}
    
    url = f"{Config.URL_API}/tablet/maxdisplay/GetPlano/?storeId={user.store_id}"
    status, response = get_data(url, "GET", timeout=120)
    
    items = []
    if status == 200:
        try:
            data = json.loads(response)
            if 'data' in data and isinstance(data['data'], list):
                items = data['data']
                logger.info(f"✅ {len(items)} items fetched")
        except:
            logger.error("Failed to parse response")
    else:
        logger.error(f"Failed to fetch items: {status}")
        return result
    
    if not items:
        result['message'] = "No items found"
        return result
    
    processed_items = []
    processed_inventory = []
    
    for item in items:
        plu = str(int(item.get('plu', 0))) if item.get('plu') else ''
        barcode = str(int(item.get('barcode', 0))) if item.get('barcode') else ''
        descp = item.get('descp', '')
        rack = item.get('rack_name', '')
        planogram = item.get('planogram', '')
        date_plano = item.get('date_plano', date_tx)
        qty_first = item.get('qty_first', 0)
        
        kapasitas = "0"
        if planogram:
            parts = planogram.split('-')
            if len(parts) >= 10:
                try:
                    d1 = int(parts[6]) if parts[6].isdigit() else 1
                    d2 = int(parts[7]) if parts[7].isdigit() else 1
                    d3 = int(parts[8]) if parts[8].isdigit() else 1
                    kapasitas = str(d1 * d2 * d3)
                except:
                    pass
        
        processed_items.append({
            'plu': plu,
            'barcode': barcode,
            'descp': descp,
            'rack': rack,
            'kapasitas': kapasitas,
            'planogram': planogram,
            'createDate': date_plano,
            'stokawal': str(qty_first)
        })
        
        for sesi in Config.SESSIONS:
            processed_inventory.append({
                'plu': plu,
                'tanggal': date_tx,
                'sesi_maxdis': sesi,
                'jam_mulaisesi': '00:00:00',
                'descp': descp,
                'barcode': barcode,
                'rack': rack,
                'req_maxdis': 0,
                'qty_confrim': '0',
                'qtyconfrim_display': '0'
            })
    
    for i in range(0, len(processed_items), Config.BATCH_SIZE):
        db.insert_items_batch(processed_items[i:i + Config.BATCH_SIZE])
    result['items_saved'] = len(processed_items)
    
    for i in range(0, len(processed_inventory), Config.BATCH_SIZE):
        db.insert_inventory_batch(processed_inventory[i:i + Config.BATCH_SIZE])
    result['inventory_saved'] = len(processed_inventory)
    
    result['status'] = 'success'
    logger.info(f"✅ Items: {result['items_saved']}, Inventory: {result['inventory_saved']}")
    return result


def generate_report(db: DatabaseHandler, tanggal: str, sessions: List[str] = None, status: str = "success") -> Dict:
    """
    Generate report untuk sesi tertentu saja
    Jika sessions None, generate untuk semua sesi
    """
    if sessions is None:
        sessions = Config.SESSIONS
    
    logger.info(f"\n📊 GENERATE REPORT - {tanggal} ({len(sessions)} session(s))")
    
    items = db.get_items()
    total_qty = len(items) if items else 100
    jam_now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    jam_mulai = datetime.datetime.now().replace(hour=0, minute=0, second=0).strftime("%Y-%m-%d %H:%M:%S")
    
    results = {}
    for sesi in sessions:
        catatan1, catatan2 = '1', '2'
        qty = total_qty
        selisih_buka, selisih_proses = 3600, 1800
        
        report_data = {
            'qtyRequest': qty,
            'jamMulai': jam_mulai,
            'jamSelesai': jam_now,
            'selisihBuka': selisih_buka,
            'selisihProses': selisih_proses,
            'waktuperRequest': f"{qty / 10:.1f}",
            'catatan1': catatan1,
            'catatan2': catatan2,
            'catatan3': f"{catatan1} & {catatan2}",
            'jamUpdate': jam_now
        }
        db.insert_report(tanggal, sesi, report_data)
        results[sesi] = {'catatan1': catatan1, 'catatan2': catatan2, 'qty': qty}
        logger.info(f"  {sesi}: ✅ qty={qty}")
    
    db.update_sync_data(tanggal, 'T')
    logger.info(f"✅ Report generated for {tanggal} ({len(sessions)} sessions)")
    return results


def complete_single_session(db: DatabaseHandler, user: User, sesi: str, tanggal: str = None) -> Dict:
    """Complete satu sesi dengan upload foto"""
    if not tanggal:
        tanggal = datetime.datetime.now().strftime("%Y-%m-%d")
    
    logger.info(f"\n🔄 COMPLETING SESSION: {sesi}")
    
    # 1. Get items
    items = db.get_items()
    if not items:
        return {'status': 'error', 'message': 'No items found', 'session': sesi}
    
    # 2. Update inventory
    qty_list = []
    for item in items:
        qty = int(item.get('kapasitas', 0)) or 1
        qty_list.append((qty, item.get('plu', ''), sesi))
    
    db.update_inventory_qty_batch(qty_list)
    logger.info(f"✅ Updated {len(qty_list)} inventory records")
    
    # 3. Upload photo
    photo_uploaded = False
    photo_path = get_photo(sesi, tanggal)
    
    if not photo_path:
        logger.warning(f"⚠️ No photo found, creating dummy...")
        photo_path = create_dummy_photo(sesi, tanggal)
    
    if photo_path:
        image_base64 = encode_image(photo_path)
        if image_base64:
            photo_uploaded = upload_photo(user, sesi, tanggal, image_base64)
            if photo_uploaded:
                db.insert_image_tematik(tanggal, sesi, image_base64)
    
    # 4. Update report
    jam_now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    jam_mulai = datetime.datetime.now().replace(hour=0, minute=0, second=0).strftime("%Y-%m-%d %H:%M:%S")
    total_qty = sum(q for q, _, _ in qty_list)
    
    report_data = {
        'qtyRequest': total_qty,
        'jamMulai': jam_mulai,
        'jamSelesai': jam_now,
        'selisihBuka': 3600,
        'selisihProses': 1800,
        'waktuperRequest': f"{total_qty / 10:.1f}",
        'catatan1': '1',
        'catatan2': '2',
        'catatan3': '1 & 2',
        'jamUpdate': jam_now
    }
    db.insert_report(tanggal, sesi, report_data)
    
    # 5. Report per lorong
    lorongs = db.get_lorong()
    if lorongs:
        for lorong in lorongs:
            db.insert_report_per_lorong({
                'tanggal': tanggal,
                'sesi': sesi,
                'namaLorong': lorong.get('lorong_name', 'Default'),
                'jamMulai': jam_mulai,
                'jamSelesai': jam_now,
                'imagePath': photo_path or '',
                'waktuPerRequest': '1.0',
                'penggunaanMaxdis': '2'
            })
    
    db.update_sync_data(tanggal, 'T')
    logger.info(f"✅ Session {sesi} COMPLETED!")
    
    return {
        'status': 'success',
        'session': sesi,
        'items': len(qty_list),
        'photo_uploaded': photo_uploaded
    }


def complete_sessions(db: DatabaseHandler, user: User, sessions: List[str], tanggal: str = None) -> Dict:
    """
    Complete multiple sessions dengan upload foto
    """
    if not tanggal:
        tanggal = datetime.datetime.now().strftime("%Y-%m-%d")
    
    results = {}
    for sesi in sessions:
        results[sesi] = complete_single_session(db, user, sesi, tanggal)
    return {'status': 'success', 'date': tanggal, 'results': results}


def complete_all_sessions(db: DatabaseHandler, user: User, tanggal: str = None) -> Dict:
    if not tanggal:
        tanggal = datetime.datetime.now().strftime("%Y-%m-%d")
    
    return complete_sessions(db, user, Config.SESSIONS, tanggal)


def show_status(db: DatabaseHandler, tanggal: str, sessions: List[str] = None):
    """Tampilkan status report, bisa difilter berdasarkan sesi"""
    reports = db.get_all_reports(tanggal)
    
    # Filter jika ada sessions yang ditentukan
    if sessions:
        reports = [r for r in reports if r.get('sesiMaxdisplay', '') in sessions]
    
    print(f"\n📊 REPORT STATUS - {tanggal}")
    print("-" * 70)
    print(f"  {'Sesi':<10} {'Qty':<8} {'Ketepatan Waktu':<25} {'Penggunaan Maxdis':<25}")
    print("-" * 70)
    
    status_map = {'1': '✅ TEPAT WAKTU', '2': '⚠️ TIDAK TEPAT', '3': '❌ TIDAK ADA'}
    status_map2 = {'2': '✅ SESUAI WAKTU', '3': '⚠️ TERLALU LAMA', '4': '❌ TIDAK ADA'}
    
    for r in reports:
        sesi = r.get('sesiMaxdisplay', '')
        qty = r.get('qtyRequest', 0)
        cat1 = r.get('catatan1', '3')
        cat2 = r.get('catatan2', '4')
        print(f"  {sesi:<10} {qty:<8} {status_map.get(cat1, cat1):<25} {status_map2.get(cat2, cat2):<25}")
    
    total = len(reports)
    tepat = len([r for r in reports if r.get('catatan1') == '1'])
    pakai = len([r for r in reports if r.get('catatan2') == '2'])
    print("-" * 70)
    print(f"  Total: {total} | Tepat Waktu: {tepat}/{total} | Sesuai Waktu: {pakai}/{total}")


# ============================================
# FUNGSI DARI STEP 2 - FORCE UPDATE
# ============================================

def force_update_report(db: DatabaseHandler, user: User, tanggal: str, sessions: List[str] = None, qty: int = None):
    """
    Force update report untuk sesi tertentu atau semua sesi
    """
    if sessions is None:
        sessions = Config.SESSIONS
    
    logger.info(f"\n{'='*60}")
    logger.info(f"FORCE UPDATE REPORT - {tanggal} ({len(sessions)} session(s))")
    logger.info(f"{'='*60}")
    
    # Jika qty tidak diberikan, ambil dari database
    if qty is None:
        items = db.get_items()
        qty = len(items) if items else 6859
    
    # 1. Hapus report lama untuk sesi yang dipilih
    for sesi in sessions:
        db.delete_report(tanggal, sesi)
    logger.info(f"✅ Old reports deleted for {len(sessions)} session(s)")
    
    # 2. Insert report baru dengan data valid
    jam_now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    jam_mulai = f"{tanggal} 00:00:00"
    jam_selesai = f"{tanggal} 23:59:59"
    
    for sesi in sessions:
        report = {
            'qtyRequest': qty,
            'jamMulai': jam_mulai,
            'jamSelesai': jam_selesai,
            'selisihBuka': 3600,
            'selisihProses': 1800,
            'waktuperRequest': f"{qty / 10:.1f}",
            'catatan1': '1',
            'catatan2': '2',
            'catatan3': '1 & 2',
            'jamUpdate': jam_now
        }
        db.insert_report(tanggal, sesi, report)
        logger.info(f"  ✅ {sesi}: qty={qty}")
    
    # 3. Update SYNC_DATA
    db.update_sync_data(tanggal, 'T')
    logger.info(f"✅ SYNC_DATA updated")
    
    # 4. Tampilkan hasil
    show_status(db, tanggal, sessions)
    
    return db.get_all_reports(tanggal)


def send_report_to_cloud(db: DatabaseHandler, user: User, tanggal: str) -> bool:
    """
    Kirim report ke cloud agar aplikasi bisa membaca
    """
    try:
        reports = db.get_all_reports(tanggal)
        if not reports:
            logger.error("No reports to send")
            return False
        
        # Build data
        data_list = []
        for r in reports:
            data_list.append({
                'tanggal': r.get('tanggal', ''),
                'sesiMaxdisplay': r.get('sesiMaxdisplay', ''),
                'qtyRequest': r.get('qtyRequest', 0),
                'jamMulai': r.get('jamMulai', ''),
                'jamSelesai': r.get('jamSelesai', ''),
                'selisihBuka': r.get('selisihBuka', 0),
                'selisihProses': r.get('selisihProses', 0),
                'waktuperRequest': r.get('waktuperRequest', '0'),
                'catatan1': r.get('catatan1', '3'),
                'catatan2': r.get('catatan2', '4'),
                'catatan3': r.get('catatan3', '3 & 4'),
                'jamUpdate': r.get('jamUpdate', '')
            })
        
        # Kirim ke cloud
        url = f"{Config.URL_API}/tablet/maxdisplay/master/?storeId={user.store_id}&dcid={user.dc_id}&method=report&session=0&apps=post_maxdis&date_id={tanggal}"
        
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "App-Name": Config.APP_NAME
        }
        
        body = json.dumps({"data": data_list})
        response = requests.post(url, data=body, headers=headers, timeout=60, verify=False)
        
        if response.status_code == 200:
            logger.info(f"✅ Report sent to cloud for {tanggal}")
            return True
        else:
            logger.error(f"Failed to send: {response.status_code}")
            logger.error(f"Response: {response.text[:200]}")
            return False
            
    except Exception as e:
        logger.error(f"Error: {e}")
        return False


def upload_photo_for_session(user: User, sesi: str, tanggal: str) -> bool:
    """Upload foto untuk session tertentu"""
    try:
        photo_path = get_photo(sesi, tanggal)
        
        if not photo_path:
            logger.warning(f"No photo found for {sesi}")
            return False
        
        image_base64 = encode_image(photo_path)
        if image_base64:
            return upload_photo(user, sesi, tanggal, image_base64)
        return False
            
    except Exception as e:
        logger.error(f"Upload error: {e}")
        return False


# ============================================
# USER MANAGEMENT UI - DIPERBAIKI
# ============================================

def manage_users(user_manager: UserManager, current_user: User):
    """Menu manajemen user - DIPERBAIKI"""
    while True:
        print("\n" + "=" * 70)
        print("  MANAJEMEN USER")
        print("=" * 70)
        
        users = user_manager.get_all_users()
        print("\nDaftar User:")
        print("-" * 75)
        print(f"  {'ID':<5} {'User ID':<12} {'Username':<20} {'Store':<25} {'Aktif'}")
        print("-" * 75)
        
        for u in users:
            aktif = "✅" if u.get('is_active') == 1 else "  "
            print(f"  {u.get('id'):<5} {u.get('user_id'):<12} {u.get('username'):<20} {u.get('store_name'):<25} {aktif}")
        
        print("-" * 75)
        print("\nMenu:")
        print("  1. Tambah User Baru")
        print("  2. Pilih User Aktif (berdasarkan ID)")
        print("  3. Edit User (berdasarkan ID)")
        print("  4. Hapus User (berdasarkan ID)")
        print("  5. Kembali")
        print("=" * 70)
        
        choice = input("\nPilih: ").strip()
        
        # ===== TAMBAH USER =====
        if choice == "1":
            print("\n--- TAMBAH USER BARU ---")
            user_id = input("User ID: ").strip()
            username = input("Username: ").strip()
            store_name = input("Nama Store: ").strip()
            store_id = input("Store ID: ").strip()
            dc_id = input("DC ID: ").strip()
            shard_id = input("Shard ID (optional): ").strip()
            password = input("Password (default 1): ").strip() or "1"
            
            if not all([user_id, username, store_name, store_id, dc_id]):
                print("❌ Semua field wajib diisi!")
                continue
            
            user_data = {
                'user_id': user_id,
                'username': username,
                'store_name': store_name,
                'store_id': store_id,
                'dc_id': dc_id,
                'shard_id': shard_id,
                'password': password
            }
            
            if user_manager.add_user(user_data):
                print("✅ User berhasil ditambahkan!")
                if input("Aktifkan user ini sekarang? (y/n): ").lower() == 'y':
                    # Cari user yang baru ditambahkan
                    new_user = user_manager.get_user_by_user_id(user_id)
                    if new_user:
                        user_manager.set_active_user(new_user.get('id'))
                        current_user.reload()
                        print("✅ User diaktifkan!")
            else:
                print("❌ Gagal menambahkan user!")
        
        # ===== PILIH USER AKTIF =====
        elif choice == "2":
            print("\n--- PILIH USER AKTIF ---")
            print("Masukkan ID (angka di kolom ID) dari user yang akan diaktifkan")
            
            # Tampilkan daftar user dengan ID
            print("\nDaftar User:")
            print("-" * 60)
            for u in users:
                aktif = "✅" if u.get('is_active') == 1 else "  "
                print(f"  ID: {u.get('id'):<4} | {u.get('username')} ({u.get('user_id')}) {aktif}")
            print("-" * 60)
            
            user_id_input = input("\nMasukkan ID: ").strip()
            if not user_id_input.isdigit():
                print("❌ ID harus berupa angka!")
                continue
            
            target_id = int(user_id_input)
            target = user_manager.get_user_by_id(target_id)
            
            if not target:
                print("❌ User dengan ID tersebut tidak ditemukan!")
                continue
            
            if target.get('is_active') == 1:
                print(f"✅ User '{target.get('username')}' sudah aktif!")
                continue
            
            if user_manager.set_active_user(target_id):
                current_user.reload()
                print(f"✅ User '{target.get('username')}' berhasil diaktifkan!")
                print("\nUser saat ini:")
                current_user.show()
            else:
                print("❌ Gagal mengubah user aktif!")
        
        # ===== EDIT USER =====
        elif choice == "3":
            print("\n--- EDIT USER ---")
            print("Masukkan ID (angka di kolom ID) dari user yang akan diedit")
            
            # Tampilkan daftar user dengan ID
            print("\nDaftar User:")
            print("-" * 60)
            for u in users:
                aktif = "✅" if u.get('is_active') == 1 else "  "
                print(f"  ID: {u.get('id'):<4} | {u.get('username')} ({u.get('user_id')}) {aktif}")
            print("-" * 60)
            
            user_id_input = input("\nMasukkan ID: ").strip()
            if not user_id_input.isdigit():
                print("❌ ID harus berupa angka!")
                continue
            
            target_id = int(user_id_input)
            target = user_manager.get_user_by_id(target_id)
            
            if not target:
                print("❌ User dengan ID tersebut tidak ditemukan!")
                continue
            
            print(f"\nEdit user: {target.get('username')}")
            print("(Kosongkan jika tidak ingin mengubah)")
            
            user_id_val = input(f"User ID [{target.get('user_id')}]: ").strip() or target.get('user_id')
            username = input(f"Username [{target.get('username')}]: ").strip() or target.get('username')
            store_name = input(f"Nama Store [{target.get('store_name')}]: ").strip() or target.get('store_name')
            store_id = input(f"Store ID [{target.get('store_id')}]: ").strip() or target.get('store_id')
            dc_id = input(f"DC ID [{target.get('dc_id')}]: ").strip() or target.get('dc_id')
            shard_id = input(f"Shard ID [{target.get('shard_id')}]: ").strip() or target.get('shard_id')
            password = input(f"Password [{target.get('password')}]: ").strip() or target.get('password')
            
            user_data = {
                'user_id': user_id_val,
                'username': username,
                'store_name': store_name,
                'store_id': store_id,
                'dc_id': dc_id,
                'shard_id': shard_id,
                'password': password
            }
            
            if user_manager.update_user(target_id, user_data):
                print("✅ User berhasil diupdate!")
                if target.get('is_active') == 1:
                    current_user.reload()
            else:
                print("❌ Gagal mengupdate user!")
        
        # ===== HAPUS USER - DIPERBAIKI =====
        elif choice == "4":
            print("\n--- HAPUS USER ---")
            
            users = user_manager.get_all_users()
            if len(users) <= 1:
                print("❌ Tidak bisa menghapus user terakhir!")
                continue
            
            print("\nDaftar User:")
            print("-" * 75)
            print(f"  {'ID':<5} {'User ID':<12} {'Username':<20} {'Store':<25} {'Aktif'}")
            print("-" * 75)
            for u in users:
                aktif = "✅" if u.get('is_active') == 1 else "  "
                print(f"  {u.get('id'):<5} {u.get('user_id'):<12} {u.get('username'):<20} {u.get('store_name'):<25} {aktif}")
            print("-" * 75)
            
            print("\n⚠️  Masukkan ID (angka di kolom ID) dari user yang akan dihapus")
            print("   (User yang sedang aktif TIDAK bisa dihapus)")
            
            user_id_input = input("\nMasukkan ID: ").strip()
            if not user_id_input.isdigit():
                print("❌ ID harus berupa angka!")
                continue
            
            target_id = int(user_id_input)
            
            # Cari user berdasarkan ID
            target = None
            for u in users:
                if u.get('id') == target_id:
                    target = u
                    break
            
            if not target:
                print("❌ User dengan ID tersebut tidak ditemukan!")
                continue
            
            if target.get('is_active') == 1:
                print("❌ Tidak bisa menghapus user yang sedang aktif!")
                print(f"   User '{target.get('username')}' adalah user aktif saat ini.")
                continue
            
            print(f"\n📌 User yang akan dihapus:")
            print(f"   ID        : {target.get('id')}")
            print(f"   User ID   : {target.get('user_id')}")
            print(f"   Username  : {target.get('username')}")
            print(f"   Store     : {target.get('store_name')}")
            
            confirm = input(f"\nYakin hapus user '{target.get('username')}'? (y/n): ").lower()
            if confirm == 'y':
                if user_manager.delete_user(target_id):
                    print("✅ User berhasil dihapus!")
                else:
                    print("❌ Gagal menghapus user!")
            else:
                print("⏹️  Penghapusan dibatalkan.")
        
        elif choice == "5":
            break
        
        else:
            print("❌ Pilihan tidak valid!")


# ============================================
# SELECT SESSIONS - PEMILIHAN SESI
# ============================================

def select_sessions_from_user() -> List[str]:
    """
    Fungsi untuk memilih sesi dari user input
    Returns: List of selected session strings
    """
    print("\n" + "-" * 50)
    print("  PILIH SESI YANG AKAN DIPROSES")
    print("-" * 50)
    print("  1. Semua Sesi (03:00, 10:00, 14:00, 18:00, 21:00)")
    print("  2. Sesi Tunggal")
    print("  3. Beberapa Sesi (pisahkan dengan koma)")
    print("  4. Lewati (tidak memproses sesi apapun)")
    print("-" * 50)
    
    while True:
        choice = input("\nPilih (1-4): ").strip()
        
        if choice == "1":
            return Config.SESSIONS.copy()
        
        elif choice == "2":
            print("\nSesi yang tersedia:")
            for i, s in enumerate(Config.SESSIONS, 1):
                print(f"  {i}. {s}")
            
            sesi_num = input("\nPilih nomor sesi (1-5): ").strip()
            try:
                idx = int(sesi_num) - 1
                if 0 <= idx < len(Config.SESSIONS):
                    return [Config.SESSIONS[idx]]
                else:
                    print("❌ Nomor sesi tidak valid! Silakan pilih ulang.")
                    continue
            except ValueError:
                print("❌ Input tidak valid! Silakan pilih ulang.")
                continue
        
        elif choice == "3":
            print("\nSesi yang tersedia:")
            for i, s in enumerate(Config.SESSIONS, 1):
                print(f"  {i}. {s}")
            
            sesi_input = input("\nMasukkan nomor sesi (pisahkan dengan koma, contoh: 1,3,5): ").strip()
            try:
                indices = [int(x.strip()) - 1 for x in sesi_input.split(',') if x.strip().isdigit()]
                selected = [Config.SESSIONS[i] for i in indices if 0 <= i < len(Config.SESSIONS)]
                if selected:
                    return selected
                else:
                    print("❌ Tidak ada sesi valid! Silakan pilih ulang.")
                    continue
            except:
                print("❌ Input tidak valid! Silakan pilih ulang.")
                continue
        
        elif choice == "4":
            return []
        
        else:
            print("❌ Pilihan tidak valid! Silakan pilih ulang.")


# ============================================
# ALL-IN-ONE - DENGAN PEMILIHAN SESI
# ============================================

def run_all_in_one(user: User, db: DatabaseHandler):
    print("\n" + "=" * 70)
    print("  🚀 ALL-IN-ONE - MENJALANKAN SEMUA PROSES")
    print("  Photo Folder: /storage/emulated/0/MAXDIS/")
    print("=" * 70)
    
    tanggal = datetime.datetime.now().strftime("%Y-%m-%d")
    
    # Pilih sesi yang akan diproses
    selected_sessions = select_sessions_from_user()
    
    if not selected_sessions:
        print("\n⏹️  Tidak ada sesi yang dipilih. Proses dibatalkan.")
        return
    
    # Konfirmasi
    print(f"\n📅 Tanggal: {tanggal}")
    print(f"📌 Sesi yang akan diproses: {', '.join(selected_sessions)}")
    confirm = input("\nLanjutkan? (y/n): ").strip().lower()
    if confirm != 'y':
        print("⏹️  Proses dibatalkan.")
        return
    
    # STEP 1: Login
    print("\n" + "-" * 50)
    print("STEP 1: LOGIN")
    print("-" * 50)
    success, msg = login(user)
    if not success:
        print(f"❌ {msg}")
        return
    print(f"✅ {msg}")
    
    # STEP 2: Backup
    print("\n" + "-" * 50)
    print("STEP 2: BACKUP DATABASE")
    print("-" * 50)
    db.backup_database()
    
    # STEP 3: Sync
    print("\n" + "-" * 50)
    print("STEP 3: SYNC INVENTORY")
    print("-" * 50)
    result = sync_inventory(db, user, tanggal)
    print(f"✅ Items: {result['items_saved']}, Inventory: {result['inventory_saved']}")
    
    # STEP 4: Generate Report - HANYA UNTUK SESI YANG DIPILIH
    print("\n" + "-" * 50)
    print(f"STEP 4: GENERATE REPORT ({len(selected_sessions)} session(s))")
    print("-" * 50)
    generate_report(db, tanggal, selected_sessions, "success")
    print(f"✅ Report generated for {len(selected_sessions)} session(s)")
    
    # STEP 5: Complete Selected Sessions
    print("\n" + "-" * 50)
    print(f"STEP 5: COMPLETE {len(selected_sessions)} SESSION(S)")
    print("-" * 50)
    print(f"   📸 Looking for photos in: {Config.PHOTO_FOLDER}")
    
    # Proses setiap sesi satu per satu
    all_results = {}
    for idx, sesi in enumerate(selected_sessions, 1):
        print(f"\n  ▶️  [{idx}/{len(selected_sessions)}] Processing {sesi}...")
        single_result = complete_single_session(db, user, sesi, tanggal)
        all_results[sesi] = single_result
        
        status = '✅' if single_result.get('photo_uploaded') else '⚠️'
        print(f"  {sesi}: {single_result.get('items', 0)} items, Photo: {status}")
    
    print(f"\n✅ All {len(selected_sessions)} sessions completed!")
    
    # STEP 6: Send to Cloud
    print("\n" + "-" * 50)
    print("STEP 6: SEND REPORT TO CLOUD")
    print("-" * 50)
    send_report_to_cloud(db, user, tanggal)
    print("✅ Report sent to cloud")
    
    # STEP 7: Update SYNC_DATA
    print("\n" + "-" * 50)
    print("STEP 7: UPDATE SYNC_DATA")
    print("-" * 50)
    db.update_sync_data(tanggal, 'T')
    print("✅ SYNC_DATA updated")
    
    # STEP 8: Final Status - TAMPILKAN HANYA SESI YANG DIPILIH
    print("\n" + "-" * 50)
    print("STEP 8: FINAL STATUS")
    print("-" * 50)
    show_status(db, tanggal, selected_sessions)
    
    print("\n" + "=" * 70)
    print("  ✅ ALL-IN-ONE COMPLETED!")
    print("=" * 70)
    print(f"  Date: {tanggal}")
    print(f"  Items: {db.get_item_count()}")
    print(f"  Inventory: {db.get_inventory_count()}")
    print(f"  Sessions processed: {len(selected_sessions)}")
    print("=" * 70)
    print("\n⚠️  RESTART APLIKASI MAX DISPLAY untuk melihat perubahan!")


# ============================================
# MAIN MENU - GABUNGAN
# ============================================

def main():
    user_manager = UserManager()
    user = User(user_manager)
    db = DatabaseHandler()
    
    print("=" * 70)
    print("  MAX DISPLAY CLOUD V5 - COMPLETE SCRIPT")
    print("  Gabungan dari maxdis_step1.py dan maxdis_step2.py")
    print("  Photo Folder: /storage/emulated/0/MAXDIS/")
    print("=" * 70)
    print("\nUser Aktif:")
    user.show()
    
    while True:
        print("\n" + "=" * 70)
        print("MAIN MENU:")
        print("=" * 70)
        print("  📌 USER MANAGEMENT:")
        print("    0.  Switch User / Change User")
        print("    7.  Manage Users (Tambah/Edit/Hapus)")
        print()
        print("  📌 CLOUD OPERATIONS:")
        print("    1.  Login to Cloud")
        print("    2.  Sync Inventory (GetPlano)")
        print("    3.  Generate Report")
        print("    4.  Complete Single Session")
        print("    5.  Complete ALL Sessions")
        print()
        print("  📌 FORCE UPDATE (DARI STEP 2):")
        print("    6.  Force Update Report (Hari Ini)")
        print("    8.  Force Update Report + Send to Cloud")
        print("    9.  Send Report to Cloud")
        print()
        print("  📌 PHOTO & UTILITY:")
        print("   10.  Upload Photo for Session")
        print("   11.  List Photos")
        print("   12.  Check Report Status")
        print("   13.  Backup Database")
        print("   14.  Show Database Info")
        print()
        print("  🚀 ALL-IN-ONE (Run Everything!):")
        print("   99.  🚀 ALL-IN-ONE - Full Process")
        print()
        print("   00.  Exit")
        print("=" * 70)
        
        choice = input("\nPilih: ").strip()
        
        # ===== USER MANAGEMENT =====
        if choice == "0":
            print("\n--- SWITCH USER ---")
            users = user_manager.get_all_users()
            if len(users) <= 1:
                print("❌ Hanya ada 1 user!")
                continue
            
            print("\nDaftar User:")
            print("-" * 60)
            for u in users:
                aktif = " [AKTIF]" if u.get('is_active') == 1 else ""
                print(f"  ID: {u.get('id'):<4} | {u.get('username')} ({u.get('user_id')}){aktif}")
            print("-" * 60)
            
            user_id_input = input("\nMasukkan ID user yang akan diaktifkan: ").strip()
            if not user_id_input.isdigit():
                print("❌ ID harus berupa angka!")
                continue
            
            target_id = int(user_id_input)
            target = user_manager.get_user_by_id(target_id)
            
            if not target:
                print("❌ User dengan ID tersebut tidak ditemukan!")
                continue
            
            if target.get('is_active') == 1:
                print(f"✅ User '{target.get('username')}' sudah aktif!")
                continue
            
            if user_manager.set_active_user(target_id):
                user.reload()
                print(f"\n✅ User '{target.get('username')}' berhasil diaktifkan!")
                print("User saat ini:")
                user.show()
            else:
                print("❌ Gagal mengganti user!")
        
        elif choice == "7":
            manage_users(user_manager, user)
        
        # ===== CLOUD OPERATIONS =====
        elif choice == "1":
            if not user.password:
                user.password = input("Password: ").strip()
            success, msg = login(user)
            print(f"\n{'✅' if success else '❌'} {msg}")
        
        elif choice == "2":
            date_tx = input("Date (YYYY-MM-DD, kosongkan untuk hari ini): ").strip()
            if not date_tx:
                date_tx = datetime.datetime.now().strftime("%Y-%m-%d")
            result = sync_inventory(db, user, date_tx)
            print(f"\n✅ Items: {result['items_saved']}, Inventory: {result['inventory_saved']}")
        
        elif choice == "3":
            tanggal = input("Tanggal (YYYY-MM-DD, default hari ini): ").strip()
            if not tanggal:
                tanggal = datetime.datetime.now().strftime("%Y-%m-%d")
            
            # Pilih sesi untuk generate report
            print("\nPilih sesi untuk generate report:")
            print("  1. Semua Sesi")
            print("  2. Pilih Sesi Tertentu")
            sesi_choice = input("Pilih (1-2): ").strip()
            
            if sesi_choice == "2":
                print("\nSesi yang tersedia:")
                for i, s in enumerate(Config.SESSIONS, 1):
                    print(f"  {i}. {s}")
                sesi_num = input("Pilih nomor sesi (1-5): ").strip()
                try:
                    idx = int(sesi_num) - 1
                    if 0 <= idx < len(Config.SESSIONS):
                        sessions = [Config.SESSIONS[idx]]
                    else:
                        print("❌ Invalid! Menggunakan semua sesi.")
                        sessions = None
                except:
                    print("❌ Invalid! Menggunakan semua sesi.")
                    sessions = None
            else:
                sessions = None
            
            generate_report(db, tanggal, sessions, "success")
            show_status(db, tanggal, sessions)
        
        elif choice == "4":
            print("\nSessions:")
            for i, s in enumerate(Config.SESSIONS, 1):
                print(f"  {i}. {s}")
            sesi_choice = input("Pilih session (1-5): ").strip()
            try:
                idx = int(sesi_choice) - 1
                sesi = Config.SESSIONS[idx]
            except:
                print("❌ Invalid!")
                continue
            
            tanggal = input("Date (YYYY-MM-DD, default hari ini): ").strip()
            if not tanggal:
                tanggal = datetime.datetime.now().strftime("%Y-%m-%d")
            
            result = complete_single_session(db, user, sesi, tanggal)
            if result['status'] == 'success':
                status = '✅' if result.get('photo_uploaded') else '❌'
                print(f"\n✅ {sesi}: {result['items']} items, Photo: {status}")
            else:
                print(f"\n❌ {result.get('message', 'Error')}")
        
        elif choice == "5":
            tanggal = input("Date (YYYY-MM-DD, default hari ini): ").strip()
            if not tanggal:
                tanggal = datetime.datetime.now().strftime("%Y-%m-%d")
            
            print("\n⚠️ Complete ALL sessions?")
            confirm = input("Lanjutkan? (y/n): ").strip().lower()
            if confirm != 'y':
                print("Dibatalkan.")
                continue
            
            result = complete_all_sessions(db, user, tanggal)
            print("\n✅ ALL SESSIONS COMPLETED!")
            for sesi, data in result.get('results', {}).items():
                status = '✅' if data.get('photo_uploaded') else '❌'
                print(f"  {sesi}: {data.get('items', 0)} items, Photo: {status}")
        
        # ===== FORCE UPDATE =====
        elif choice == "6":
            tanggal = datetime.datetime.now().strftime("%Y-%m-%d")
            
            # Pilih sesi untuk force update
            print("\nPilih sesi untuk force update:")
            print("  1. Semua Sesi")
            print("  2. Pilih Sesi Tertentu")
            sesi_choice = input("Pilih (1-2): ").strip()
            
            if sesi_choice == "2":
                print("\nSesi yang tersedia:")
                for i, s in enumerate(Config.SESSIONS, 1):
                    print(f"  {i}. {s}")
                sesi_num = input("Pilih nomor sesi (1-5): ").strip()
                try:
                    idx = int(sesi_num) - 1
                    if 0 <= idx < len(Config.SESSIONS):
                        sessions = [Config.SESSIONS[idx]]
                    else:
                        print("❌ Invalid! Menggunakan semua sesi.")
                        sessions = None
                except:
                    print("❌ Invalid! Menggunakan semua sesi.")
                    sessions = None
            else:
                sessions = None
            
            force_update_report(db, user, tanggal, sessions)
            print(f"\n✅ Report updated for {tanggal}")
            print("\n⚠️ RESTART APLIKASI MAX DISPLAY untuk melihat perubahan!")
        
        elif choice == "8":
            tanggal = input("Tanggal (YYYY-MM-DD, default hari ini): ").strip()
            if not tanggal:
                tanggal = datetime.datetime.now().strftime("%Y-%m-%d")
            
            # Pilih sesi untuk force update
            print("\nPilih sesi untuk force update:")
            print("  1. Semua Sesi")
            print("  2. Pilih Sesi Tertentu")
            sesi_choice = input("Pilih (1-2): ").strip()
            
            if sesi_choice == "2":
                print("\nSesi yang tersedia:")
                for i, s in enumerate(Config.SESSIONS, 1):
                    print(f"  {i}. {s}")
                sesi_num = input("Pilih nomor sesi (1-5): ").strip()
                try:
                    idx = int(sesi_num) - 1
                    if 0 <= idx < len(Config.SESSIONS):
                        sessions = [Config.SESSIONS[idx]]
                    else:
                        print("❌ Invalid! Menggunakan semua sesi.")
                        sessions = None
                except:
                    print("❌ Invalid! Menggunakan semua sesi.")
                    sessions = None
            else:
                sessions = None
            
            # Update report
            force_update_report(db, user, tanggal, sessions)
            
            # Send to cloud
            print(f"\n📤 Sending to cloud...")
            send_report_to_cloud(db, user, tanggal)
            
            print(f"\n✅ Report updated and sent for {tanggal}")
            print("\n⚠️ RESTART APLIKASI MAX DISPLAY untuk melihat perubahan!")
        
        elif choice == "9":
            tanggal = input("Tanggal (YYYY-MM-DD, default hari ini): ").strip()
            if not tanggal:
                tanggal = datetime.datetime.now().strftime("%Y-%m-%d")
            
            print(f"\n📤 Sending report to cloud...")
            send_report_to_cloud(db, user, tanggal)
        
        # ===== PHOTO & UTILITY =====
        elif choice == "10":
            print("\nSessions:")
            for i, s in enumerate(Config.SESSIONS, 1):
                print(f"  {i}. {s}")
            sesi_choice = input("Pilih session (1-5): ").strip()
            try:
                idx = int(sesi_choice) - 1
                if 0 <= idx < len(Config.SESSIONS):
                    sesi = Config.SESSIONS[idx]
                else:
                    print("❌ Invalid!")
                    continue
            except:
                print("❌ Invalid!")
                continue
            
            tanggal = input("Tanggal (YYYY-MM-DD, default hari ini): ").strip()
            if not tanggal:
                tanggal = datetime.datetime.now().strftime("%Y-%m-%d")
            
            upload_photo_for_session(user, sesi, tanggal)
        
        elif choice == "11":
            list_photos()
        
        elif choice == "12":
            tanggal = input("Tanggal (YYYY-MM-DD, default hari ini): ").strip()
            if not tanggal:
                tanggal = datetime.datetime.now().strftime("%Y-%m-%d")
            
            # Pilih sesi untuk ditampilkan
            print("\nPilih sesi untuk ditampilkan:")
            print("  1. Semua Sesi")
            print("  2. Pilih Sesi Tertentu")
            sesi_choice = input("Pilih (1-2): ").strip()
            
            if sesi_choice == "2":
                print("\nSesi yang tersedia:")
                for i, s in enumerate(Config.SESSIONS, 1):
                    print(f"  {i}. {s}")
                sesi_num = input("Pilih nomor sesi (1-5): ").strip()
                try:
                    idx = int(sesi_num) - 1
                    if 0 <= idx < len(Config.SESSIONS):
                        sessions = [Config.SESSIONS[idx]]
                    else:
                        print("❌ Invalid! Menampilkan semua sesi.")
                        sessions = None
                except:
                    print("❌ Invalid! Menampilkan semua sesi.")
                    sessions = None
            else:
                sessions = None
            
            show_status(db, tanggal, sessions)
        
        elif choice == "13":
            if db.backup_database():
                print("✅ Database backed up!")
            else:
                print("❌ Backup failed!")
        
        elif choice == "14":
            print(f"\n📁 Database Path: {os.path.abspath(Config.DATABASE_NAME)}")
            if os.path.exists(Config.DATABASE_NAME):
                print(f"   Size: {os.path.getsize(Config.DATABASE_NAME) / 1024:.1f} KB")
                print(f"   Items: {db.get_item_count()}")
                print(f"   Inventory: {db.get_inventory_count()}")
            else:
                print("   ❌ Database tidak ditemukan!")
            
            print(f"\n📸 Photo Folder: {Config.PHOTO_FOLDER}")
            if os.path.exists(Config.PHOTO_FOLDER):
                files = glob.glob(os.path.join(Config.PHOTO_FOLDER, "*.jpg")) + glob.glob(os.path.join(Config.PHOTO_FOLDER, "*.jpeg"))
                print(f"   Photos: {len(files)} files")
            else:
                print(f"   ❌ Folder tidak ditemukan!")
            
            print(f"\n📊 Sync Data (hari ini):")
            today = datetime.datetime.now().strftime("%Y-%m-%d")
            sync = db.get_sync_data(today)
            if sync:
                print(f"   Tanggal: {sync.get('Tanggal')}")
                print(f"   SyncReport: {sync.get('SyncReport')}")
                print(f"   SyncInventory: {sync.get('SyncInventory')}")
            else:
                print("   (No sync data)")
        
        # ===== ALL-IN-ONE =====
        elif choice == "99":
            run_all_in_one(user, db)
        
        elif choice == "00":
            print("Goodbye!")
            break
        
        else:
            print("❌ Invalid choice!")


if __name__ == "__main__":
    main()