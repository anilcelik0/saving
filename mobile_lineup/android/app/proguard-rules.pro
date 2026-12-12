# Release (R8) keep rules on top of Flutter's defaults.

# WorkManager (pulled in by AdMob / Firebase) creates its Room database by reflection
# (Room.databaseBuilder -> WorkDatabase_Impl). R8 removed the generated class and the app crashed at start:
# "Failed to create an instance of androidx.work.impl.WorkDatabase".
-keep class * extends androidx.room.RoomDatabase { <init>(); }
-keep class androidx.work.impl.WorkDatabase_Impl { *; }
