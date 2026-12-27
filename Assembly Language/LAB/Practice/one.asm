.model small
.stack 100h

.data
    string1 db 'Huzii$'
    string2 db 5 dup(' $')

.code
start:
    mov ax, @data
    mov ds, ax
    mov es, ax

    lea si, string1
    cld
    mov cx, 5

l1:
    lodsb               ; Loads byte from [DS:SI] into AL and increments SI
    mov ah, 02h
    mov dl, al
    int 21h
    loop l1

    mov ah, 4ch
    int 21h
end start
