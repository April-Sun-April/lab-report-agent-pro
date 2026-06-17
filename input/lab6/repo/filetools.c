#include <stdio.h>  
#include <stdlib.h>  
#include <string.h>  
#include <fcntl.h>  
#include <unistd.h> 
#include <sys/stat.h> 
#include <errno.h>  

#define BUF_SIZE 4096 // 定义缓冲区大小为 4096 字节，用于读写文件时的临时缓冲

// 将 mode（st_mode）按 rwx 格式打印为可读字符串的辅助函数，把内核中的权限码转为刻度字符串
static void print_mode(mode_t mode) {
    char str[11] = "----------"; // 初始化权限字符串：10 个字符（类型 + 9 个权限位）
    if (S_ISDIR(mode)){
        str[0] = 'd'; // 如果是目录，首字符置为 'd'
    } 
    if (mode & S_IRUSR){
        str[1] = 'r'; // 用户读权限
    }
    if (mode & S_IWUSR) {
        str[2] = 'w'; // 用户写权限
    }
    if (mode & S_IXUSR) {
        str[3] = 'x'; // 用户执行权限
    }
    if (mode & S_IRGRP) {
        str[4] = 'r'; // 组读权限
    }
    if (mode & S_IWGRP) {
        str[5] = 'w'; // 组写权限
    }
    if (mode & S_IXGRP) {
        str[6] = 'x'; // 组执行权限
    }
    if (mode & S_IROTH) {
        str[7] = 'r'; // 其它用户读权限
    }
    if (mode & S_IWOTH) {
        str[8] = 'w'; // 其它用户写权限
    }
    if (mode & S_IXOTH) {
        str[9] = 'x'; // 其它用户执行权限
    }
    printf("%s (0%o)\n", str, mode & 0777); // 打印权限字符串和八进制表示
}

// 创建新文件的功能：提示文件名并创建（若存在则失败）
static void do_create() {
    char path[512]; // 存放用户输入的文件名
    printf("Enter filename to create: "); // 提示用户
    if (!fgets(path, sizeof(path), stdin)) { 
        return; // 读取一行输入，失败则返回
    }
    path[strcspn(path, "\r\n")] = 0; // 去除结尾的换行符（兼容 CRLF）
    int fd = open(path, O_CREAT | O_EXCL | O_WRONLY, 0644); // 以排他方式创建新文件，权限 0644
    if (fd < 0) {
        perror("open/create"); // 如果创建失败，打印错误信息
        return; // 返回上级菜单
    }
    close(fd); // 立即关闭文件描述符（只需创建文件即可）
    printf("Created '%s'\n", path); // 通知用户创建成功
}

// 写文件的功能：提示文件名，读取多行输入直到单独的 EOF 行，然后写入文件（覆盖）
static void do_write() {
    char path[512]; // 存放文件名
    char buf[BUF_SIZE]; // 临时读取用户输入的缓冲
    printf("Enter filename to write: "); // 提示输入文件名
    if (!fgets(path, sizeof(path), stdin)) {
        return; // 读取文件名
    }
    path[strcspn(path, "\r\n")] = 0; // 去除换行
    printf("Enter text (end with a single line containing only EOF):\n"); // 提示输入内容的结束标识
    size_t total = 0; // 已累计的数据长度
    char *data = NULL; // 动态缓冲指针，用于存储所有输入行
    while (fgets(buf, sizeof(buf), stdin)) { // 循环读取每一行用户输入
        if (strcmp(buf, "EOF\n") == 0 || strcmp(buf, "EOF\r\n") == 0) {
            break; // 如果用户单独输入 EOF 则结束
        }
        size_t len = strlen(buf); // 当前行长度（包括换行符）
        char *p = realloc(data, total + len); // 扩展 data 缓冲以容纳新行
        if (!p) { free(data); perror("realloc"); return; } // realloc 失败则释放并返回
        data = p; // 更新 data 指针
        memcpy(data + total, buf, len); // 将新行复制到 data 的末尾
        total += len; // 更新累计长度
    }
    if (!data) {
        data = strdup("\n"); // 如果用户没有输入任何内容，写入一个换行作为占位
    }
    int fd = open(path, O_WRONLY | O_CREAT | O_TRUNC, 0644); // 以写入方式打开文件，若存在则截断
    if (fd < 0) { 
        perror("open for write"); free(data);
         return;  // 打开失败处理
    }
    ssize_t w = write(fd, data, total); // 将缓冲写入文件
    if (w < 0){
        perror("write"); // 写入失败时打印错误
    } 
    else {
        printf("Wrote %zd bytes to %s\n", w, path); // 成功则输出写入字节数
    }
    close(fd); // 关闭文件描述符
    free(data); // 释放动态缓冲
}

// 读文件的功能：提示文件名并把文件内容打印到标准输出
static void do_read() {
    char path[512]; // 存放文件名
    char buf[BUF_SIZE]; // 读缓冲
    printf("Enter filename to read: "); // 提示用户
    if (!fgets(path, sizeof(path), stdin)) {
        return; // 读取文件名
    }
    path[strcspn(path, "\r\n")] = 0; // 去除换行
    int fd = open(path, O_RDONLY); // 以只读方式打开文件
    if (fd < 0) { 
        perror("open for read"); // 打开失败则返回并打印错误
        return; 
    } 
    ssize_t r;
    while ((r = read(fd, buf, sizeof(buf))) > 0) { // 循环读取直到 EOF
        fwrite(buf, 1, r, stdout); // 把读到的字节写到 stdout
    }
    if (r < 0) {
        perror("read"); // 如果读取出错则打印错误
    }
    else {
        printf("\n--- EOF ---\n"); // 读取结束，打印结束标记
    }
    close(fd); // 关闭文件
}

// 修改文件权限的功能：提示文件名与八进制权限字符串，调用 chmod
static void do_chmod() {
    char path[512], mode_str[16]; // path 存文件名，mode_str 存用户输入的八进制模式
    printf("Enter filename to chmod: "); // 提示文件名
    if (!fgets(path, sizeof(path), stdin)) {
        return; // 读取文件名
    }
    path[strcspn(path, "\r\n")] = 0; // 去除换行
    printf("Enter mode in octal (e.g. 0644): "); // 提示输入八进制权限
    if (!fgets(mode_str, sizeof(mode_str), stdin)) {
        return; // 读取权限字符串
    }
    mode_str[strcspn(mode_str, "\r\n")] = 0; // 去除换行
    mode_t mode = (mode_t)strtol(mode_str, NULL, 8); // 把八进制字符串转换为整数模式
    if (chmod(path, mode) < 0) {
        perror("chmod");
        return; 
    } // 调用 chmod 并处理错误
    printf("Changed mode of %s to 0%o\n", path, mode); // 输出新权限（八进制形式）
}

// 显示文件权限并返回（用于菜单的查看功能）
static void do_show_and_exit() {
    char path[512]; // 存放文件名
    struct stat st; // stat 结构用于保存文件信息
    printf("Enter filename to stat and show perms: "); // 提示用户
    if (!fgets(path, sizeof(path), stdin)){
        return; // 读取文件名
    } 
    path[strcspn(path, "\r\n")] = 0; // 去除换行
    if (stat(path, &st) < 0) { 
        perror("stat");
        return;
    } // 调用 stat 获取元信息，失败则打印错误
    printf("Permissions for %s: ", path); // 打印提示
    print_mode(st.st_mode); // 使用上面的函数格式化并打印权限
}

int main() {
    char line[32]; // 存放菜单输入行
    int choice = -1; // 存放解析后的整数选项
    while (1) {
        printf("\nfiletools menu:\n"); // 打印菜单头
        printf("0. Exit\n"); // 菜单项：退出
        printf("1. Create new file\n"); // 创建文件
        printf("2. Write file\n"); // 写文件
        printf("3. Read file\n"); // 读文件
        printf("4. Modify file permissions (chmod)\n"); // 修改权限
        printf("5. View file permissions (stat)\n"); // 查看权限
        printf("Select option: "); // 提示选择
        if (!fgets(line, sizeof(line), stdin)) break; // 读取一行输入，失败则退出循环
        choice = atoi(line); // 把输入转换为整数
        switch (choice) { // 根据选择分发到不同处理函数
            case 0: return 0; // 选 0 则程序退出
            case 1: do_create(); break; // 创建文件
            case 2: do_write(); break; // 写文件
            case 3: do_read(); break; // 读文件
            case 4: do_chmod(); break; // 修改权限
            case 5: do_show_and_exit(); break; // 查看权限
            default: printf("Invalid option\n"); // 非法选项提示
        }
    }
    return 0; 
}
