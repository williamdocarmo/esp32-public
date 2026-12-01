/* FNK0104S + EEMB LP103454 + altifalante
   PRELIMINAR: as medidas da placa/portas/altifalante abaixo sao exemplos.
   F5 permite estudar o arranjo. F6/STL exige cotas_confirmadas=true.
   Unidades: mm. Eixo X: largura em paisagem; Y: altura; Z: frente->traseira.
   Modelo proprio, nao derivado do case FNK0103 de jeepers01.
*/

peca = "montagem"; // [montagem,frente,tampa]
cotas_confirmadas = false;
mostrar_componentes = true;
explodido = 16;
$fn = 64;
eps = 0.02;

// SUBSTITUIR por medicoes da unidade real; NAO sao cotas oficiais.
placa_x = 108; // aproximacao das fotos de 03/11; confirmar de borda a borda
placa_y = 60; // aproximacao das fotos de 03/11
furos_x = 100; // estimativa: margem de 4 mm; NAO e medicao dos centros
furos_y = 52;
furo_placa_d = 3;
janela_x = 84;
janela_y = 50;
janela_offset = [0,0];
plano_apoio_pcb_z = 6;
verso_componentes_z = 12;
usb_y = 0;
usb_z = 7;
usb_largura = 14;
usb_altura = 7;
botoes_y = [-16,16];
botao_z = 7;
sd_x = 25;
sd_z = 7;
sd_largura = 20;
speaker_largura = 28; // lado curto; aproximacao fotografica
speaker_comprimento = 38; // lado longo; aproximacao fotografica
folga_speaker = 0.8; // por lado
speaker_h = 12; // espessura indicada pelo dono: 12 mm
speaker_x = 26;

// Envelope publicado pela EEMB. Medir o pack comprado, incluindo PCM/isolamento.
bateria_x = 34.5;
bateria_y = 55;
bateria_z = 10.3;
bateria_centro_x = -23;
folga_bateria = 1.2;
folga_superior_bateria = 2;
reserva_fios = 5;

parede = 2.4;
face = 2.4;
tampa_t = 2.4;
folga_placa = 0.7;
margem_bosses = 6;
raio = 4;
folga_encaixe = 0.3;
separacao_eletronica = 4;
parafuso_tampa_d = 2.8; // passagem M2.5; boss para auto-roscante, nao para insertos
piloto_tampa_d = 2;
piloto_pcb_d = 1.7; // confirmar para os parafusos da PCB; nao alargar furos da placa

cx = placa_x + 2*(parede+folga_placa+margem_bosses);
cy = placa_y + 2*(parede+folga_placa+margem_bosses);
prof = verso_componentes_z + separacao_eletronica
       + max(bateria_z+folga_superior_bateria,speaker_h+2);
boss_x = cx/2-4.5;
boss_y = cy/2-4.5;
berco_x = bateria_x + 2*folga_bateria;
berco_y = bateria_y + 2*folga_bateria + reserva_fios;

assert($preview || cotas_confirmadas,
       "EXPORTACAO BLOQUEADA: confirmar placa, furos, janela, portas, speaker e pack.");
assert(peca=="montagem" || peca=="frente" || peca=="tampa", "Peca desconhecida");
assert(furos_x<placa_x && furos_y<placa_y, "Furos fora da PCB");
assert(janela_x<placa_x && janela_y<placa_y, "Janela excede a PCB");
assert(plano_apoio_pcb_z>face && verso_componentes_z>plano_apoio_pcb_z,
       "Confirmar plano de apoio da PCB e altura dos componentes");
assert(abs(bateria_centro_x)+berco_x/2+4 < cx/2-parede,
       "Berco/fita demasiado perto da parede");
assert(berco_y/2+2 < cy/2-parede, "Bateria/fios excedem a tampa");
assert(abs(speaker_x)+speaker_largura/2+folga_speaker+2 < cx/2-parede,
       "Speaker excede a largura da tampa");
assert(speaker_comprimento/2+folga_speaker+2 < cy/2-parede,
       "Speaker excede a altura da tampa");
assert(abs(speaker_x-bateria_centro_x) > berco_x/2+speaker_largura/2+folga_speaker+4,
       "Speaker sobrepoe-se ao compartimento da bateria");

module bloco_arredondado(x,y,z,r=raio) {
    linear_extrude(height=z)
        offset(r=r) square([x-2*r,y-2*r],center=true);
}
module cantos() {
    for (x=[-boss_x,boss_x],y=[-boss_y,boss_y]) translate([x,y,0]) children();
}
module furos_pcb() {
    for (x=[-furos_x/2,furos_x/2],y=[-furos_y/2,furos_y/2])
        translate([x,y,0]) children();
}
module recortes_laterais() {
    // USB-C e acesso direto a BOOT/RESET na esquerda; confirmar coordenadas.
    translate([-cx/2-eps,usb_y-usb_largura/2,usb_z-usb_altura/2])
        cube([parede+folga_placa+margem_bosses+2,usb_largura,usb_altura]);
    for (y=botoes_y)
        translate([-cx/2-eps,y-4,botao_z-3])
            cube([parede+folga_placa+margem_bosses+2,8,6]);
    // SD no bordo inferior, com espaco para retirar o cartao.
    translate([sd_x-sd_largura/2,-cy/2-eps,sd_z-3])
        cube([sd_largura,parede+folga_placa+margem_bosses+2,6]);
}
module frente() {
    difference() {
        union() {
            difference() {
                bloco_arredondado(cx,cy,prof);
                translate([0,0,face])
                    bloco_arredondado(cx-2*parede,cy-2*parede,prof+1,2);
                translate([janela_offset[0],janela_offset[1],-eps])
                    bloco_arredondado(janela_x,janela_y,face+2*eps,1.5);
            }
            cantos() cylinder(h=prof,d=7);
            // Apoiar nos furos da PCB; nunca apertar diretamente sobre vidro/flex.
            furos_pcb() cylinder(h=plano_apoio_pcb_z,d=5.5);
        }
        cantos() translate([0,0,face]) cylinder(h=prof+1,d=piloto_tampa_d);
        furos_pcb() translate([0,0,face]) cylinder(h=prof+1,d=piloto_pcb_d);
        recortes_laterais();
        // Passagem acustica do microfone; confirmar posicao antes de exportar.
        translate([-placa_x/2+5,placa_y/2-12,-eps]) cylinder(h=face+2*eps,d=2);
    }
}
module aro_bateria() {
    // Guias baixas e abertas junto dos fios; nao sao uma prensa para a celula.
    difference() {
        translate([bateria_centro_x,0,tampa_t])
            difference() {
                bloco_arredondado(berco_x+2.4,berco_y+2.4,3,2);
                translate([0,0,-eps]) bloco_arredondado(berco_x,berco_y,4,1);
            }
        translate([bateria_centro_x-6,berco_y/2-2,tampa_t-eps]) cube([12,7,5]);
    }
}
module grelha() {
    // Grelha retangular; manter a membrana livre de contacto com a tampa.
    for(x=[-speaker_largura/2+4:4:speaker_largura/2-4],
        y=[-speaker_comprimento/2+4:4:speaker_comprimento/2-4])
        translate([speaker_x+x,y,-eps]) cylinder(h=tampa_t+2*eps,d=2);
}
module berco_speaker() {
    // Guias baixas, sem parafusos ou prensa sobre o altifalante.
    ix = speaker_largura + 2*folga_speaker;
    iy = speaker_comprimento + 2*folga_speaker;
    translate([speaker_x,0,tampa_t]) difference() {
        bloco_arredondado(ix+4,iy+4,3,4);
        translate([0,0,-eps]) bloco_arredondado(ix,iy,4,3);
        translate([-4,-iy/2-3,-eps]) cube([8,7,5]);
    }
}
module tampa() {
    difference() {
        union() {
            bloco_arredondado(cx,cy,tampa_t);
            // Lingueta de alinhamento, aliviada nos bosses estruturais.
            difference() {
                translate([0,0,tampa_t]) difference() {
                    bloco_arredondado(cx-2*parede-2*folga_encaixe,
                                      cy-2*parede-2*folga_encaixe,1.6,2);
                    translate([0,0,-eps])
                        bloco_arredondado(cx-2*parede-3,cy-2*parede-3,2,1);
                }
                cantos() cylinder(h=tampa_t+3,d=9);
            }
            aro_bateria();
            berco_speaker();
        }
        cantos() translate([0,0,-eps]) cylinder(h=tampa_t+3,d=parafuso_tampa_d);
        grelha();
        // Passagens para fita textil/velcro solta, fora do envelope da bateria.
        for(x=[bateria_centro_x-berco_x/2-2.8,bateria_centro_x+berco_x/2+2.8])
            translate([x-1.2,-6,-eps]) cube([2.4,12,tampa_t+2*eps]);
        translate([0,-cy/2+5,-eps]) linear_extrude(height=0.6)
            text("PROTOTIPO FNK0104S",size=3,halign="center");
    }
}
module componentes() {
    // Volumes ilustrativos; nao reproduzem a posicao dos componentes da PCB.
    color([0.1,0.25,0.2,0.45]) translate([-placa_x/2,-placa_y/2,plano_apoio_pcb_z])
        cube([placa_x,placa_y,1.6]);
    color([0.95,0.6,0.15,0.75])
        translate([bateria_centro_x-bateria_x/2,-bateria_y/2,prof-bateria_z])
            cube([bateria_x,bateria_y,bateria_z]);
    color([0.25,0.3,0.4,0.75]) translate([speaker_x,0,prof-speaker_h])
        bloco_arredondado(speaker_largura,speaker_comprimento,speaker_h,3);
}

if(peca=="frente") frente();
else if(peca=="tampa") tampa();
else {
    color([0.2,0.3,0.4,0.6]) frente();
    if(mostrar_componentes) componentes();
    translate([0,0,prof+tampa_t+explodido]) rotate([180,0,0])
        color([0.65,0.7,0.75,0.8]) tampa();
}
