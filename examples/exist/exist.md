# Exist

ExIsT la game chien thuat truu tuong cho 2 nguoi choi tren ban co 8 x 8. Muc tieu la buoc doi thu bi Dong Bang: khi bat dau luot, doi thu khong con bat ky hanh dong hop le nao de Dat, Di chuyen, hoac Nhay.

Tai lieu nay tom tat Core Rulebook v1.0, ban goc.

## Thanh phan

- 1 ban co 8 x 8.
- 16 quan co hai mat: Trang va Den.
- Moi nguoi choi bat dau voi 8 quan trong kho.
- Trang di truoc.

Quan bi loai khoi ban co se doi quyen so huu sang nguoi vua loai no va duoc dua vao kho cua nguoi do. Tong so quan trong game luon la 16, nhung kho cua mot nguoi choi co the vuot qua 8 sau khi bat quan.

## Khai niem

- Empty square: o trong, khong co quan.
- Reserve: kho quan chua nam tren ban.
- Adjacent: mot trong 8 o ke canh, tinh ca duong cheo.
- Line: toan bo hang, cot, hoac duong cheo. Moi duong cheo tren ban deu duoc tinh.
- Temporary state: trang thai ngay sau khi quan den o dich, truoc khi quan bi loai duoc lay khoi ban.
- Final state: trang thai sau khi moi muc tieu bi loai da duoc xu ly dong thoi.

## Gioi han trang thai cuoi

Sau moi hanh dong, trang thai cuoi hop le phai thoa:

- Moi hang co toi da 2 quan.
- Moi cot co toi da 2 quan.
- Moi duong cheo co toi da 2 quan.
- Moi quan co toi da 2 quan trong 8 o ke cua no.

Mot hanh dong co the tam thoi vi pham cac gioi han nay neu hanh dong do tao it nhat 1 muc tieu loai bo hop le, va sau khi loai bo dong thoi thi trang thai cuoi hop le.

## Hanh dong

Trong luot cua minh, nguoi choi phai thuc hien it nhat 1 hanh dong hop le va toi da 2 hanh dong.

### Place

Dat 1 quan tu kho len 1 o trong.

Place hop le khi:

- Nguoi choi con it nhat 1 quan trong kho.
- O dich dang trong.
- Sau khi xu ly muc tieu loai bo, trang thai cuoi hop le.

### Move

Di chuyen 1 quan cua ban sang 1 o trong ke ben theo 8 huong.

Move hop le khi:

- Quan duoc chon thuoc ve ban.
- O dich dang trong va ke voi o xuat phat.
- Sau khi xu ly muc tieu loai bo, trang thai cuoi hop le.

Viec quan roi o xuat phat khong tu tao loai bo. Loai bo bang Move chi co the duoc kich hoat boi su xuat hien cua quan tai o dich.

### Jump

Nhay 1 quan cua ban qua dung 1 quan dong minh ke ben, roi dap xuong o trong ngay phia sau quan do tren cung hang, cot, hoac duong cheo.

Jump hop le khi:

- Quan nhay va quan bi nhay qua deu thuoc ve ban.
- Quan bi nhay qua nam ke quan nhay.
- O dap la o ngay phia sau quan bi nhay qua tren cung mot duong thang.
- O dap dang trong.
- Chi co dung 1 quan bi nhay qua.
- Sau khi xu ly muc tieu loai bo, trang thai cuoi hop le.

Quan bi nhay qua van o nguyen tren ban. Khong duoc nhay qua quan doi thu.

## Loai bo

Moi muc tieu loai bo cua cung mot hanh dong duoc xac dinh tren cung temporary state, danh dau truoc, roi lay khoi ban dong thoi. Mot hanh dong khong tao chuoi loai bo tiep theo.

### Place va Move: loai bo bang adjacency

Sau khi quan duoc Place hoac Move den o dich, kiem tra moi quan doi thu ke o dich.

Quan doi thu bi loai neu:

1. Quan vua den o dich ke voi quan doi thu.
2. Truoc hanh dong, quan doi thu co dung 2 quan ke.
3. Su xuat hien tai o dich lam so quan ke cua quan doi thu tang tu 2 len 3.

Moi quan ke deu duoc tinh, khong phan biet chu so huu. Neu Move tu mot o ke muc tieu sang mot o khac van ke muc tieu, tong so quan ke khong tang, nen khong tao loai bo.

### Jump: loai bo bang line

Sau khi quan Jump dap xuong o dich, kiem tra 4 line di qua o dap: hang, cot, va hai duong cheo.

Mot line tao muc tieu loai bo neu line do co dung 3 quan:

- Quan vua Jump.
- Dung 1 quan khac cua nguoi Jump.
- Dung 1 quan doi thu.

Quan doi thu tren line do bi loai. Ba quan khong can dung lien nhau, va quan dong minh con lai khong bat buoc la quan vua bi nhay qua.

Neu nhieu line cung thoa dieu kien, tat ca muc tieu hop le bi loai. Mot quan chi bi loai mot lan.

## Cau truc luot

- Hanh dong dau tien co the co hoac khong co loai bo.
- Neu hanh dong dau tien loai it nhat 1 quan, luot ket thuc ngay.
- Neu hanh dong dau tien khong loai quan, nguoi choi co the ket thuc luot hoac lam hanh dong thu hai.
- Hanh dong thu hai phai khac loai voi hanh dong dau tien.
- Hanh dong thu hai khong duoc loai bat ky quan nao.
- Khong duoc bo ca luot neu dang co it nhat 1 hanh dong hop le.

## Ket thuc

### Dong Bang

Khi mot nguoi choi bat dau luot va khong co bat ky hanh dong Place, Move, hoac Jump hop le nao, nguoi do thua ngay. Chi can kiem tra kha nang thuc hien hanh dong dau tien.

### Harmony

Sau khi mot hanh dong duoc xu ly hoan toan, neu ca 16 quan cung nam tren ban trong mot trang thai hop le, game hoa ngay bang Harmony.

Harmony khong yeu cau moi ben so huu dung 8 quan, chi yeu cau tong 16 quan dang ton tai hop le tren ban.

