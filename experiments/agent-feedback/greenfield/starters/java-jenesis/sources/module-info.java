/**
 * @jenesis.release 25
 * @jenesis.main navigation.Main
 * @jenesis.pin com.fasterxml.jackson.core/jackson-annotations 2.21 SHA-256/53ca085f4a150f703f49e1aabd935bd03b43e1ea3d55d135438292af22cef56b
 * @jenesis.pin com.fasterxml.jackson.core/jackson-core 2.21.2 SHA-256/12e8655b100267b44d0f14d01b1f5082a5105e616174dc4307be1a761e92407b
 * @jenesis.pin com.fasterxml.jackson.core/jackson-databind 2.21.2 SHA-256/8c982f01f148d805f0aaac2339011244757e0df7c6ff8951f2fa3f433b8ed849
 * @jenesis.pin com.fasterxml.jackson.databind 2.21.2 SHA-256/8c982f01f148d805f0aaac2339011244757e0df7c6ff8951f2fa3f433b8ed849
 * @jenesis.pin maven/com.fasterxml.jackson.core/jackson-annotations/pom 2.21 SHA-256/71cac5392151e2a528cc9a09179f0a334179f05c52f8e596cf58ddf12bb27f2b
 * @jenesis.pin maven/com.fasterxml.jackson.core/jackson-core/pom 2.21.2 SHA-256/bab0e5599649ccb5ab21a9cf9d2e57192de1e48e6d23524dc253d62fc73c9634
 * @jenesis.pin maven/com.fasterxml.jackson.core/jackson-databind/pom 2.21.2 SHA-256/cf8e0ecdc35f02da06e27f4157600ba9d7649c5272e4d6b795ef2a42f070a262
 * @jenesis.pin maven/com.fasterxml.jackson/jackson-base/pom 2.21.2 SHA-256/38c7898c763b8991fffbd769459972e0176bf0c505c739518c70f7c57d16eed7
 * @jenesis.pin maven/com.fasterxml.jackson/jackson-bom/pom 2.21.2 SHA-256/bc6c549e632927bb9d8a0ada20c8467b5007d3b797c7f5db03a9b60d1de59be3
 * @jenesis.pin maven/com.fasterxml.jackson/jackson-parent/pom 2.21 SHA-256/3851df627faeb46887b956104630b74a8bbb5f7de22e974cf15982e20e0373de
 * @jenesis.pin maven/com.fasterxml/oss-parent/pom 75 SHA-256/fcbbf1c18c9047e6917d384f2064e21b42a58fc85fb0523a9e2e015eff7c619d
 * @jenesis.pin maven/org.junit/junit-bom/pom 5.14.1 SHA-256/01b01dfa366550b40ac5760548a7d728b6109d17c451e83864d1e5e0ce862c94
 */
module navigation {
    requires com.fasterxml.jackson.databind;
    requires jdk.httpserver;

    exports navigation;
}
